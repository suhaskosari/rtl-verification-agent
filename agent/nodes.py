import os
import pathlib

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from openai import RateLimitError

from agent.state import AgentState

# ---------------------------------------------------------------------------
# Hardcoded mock responses — used when the OpenAI quota is exhausted
# ---------------------------------------------------------------------------
_MOCK_UVM_SEQUENCES = """\
[MOCK RESPONSE — OpenAI quota exceeded]

UVM Test Sequence Description for traffic_light_fsm:

1. STIMULUS PLAN
   a. Reset sequence: Assert rst_n=0 for 2 clock cycles to initialise the FSM
      to the RED state, then de-assert (rst_n=1).
   b. Normal advance sequence: Drive go=1 for 6 consecutive cycles to walk the
      FSM through RED → GREEN → YELLOW → RED → GREEN → YELLOW, verifying each
      state transition.
   c. Hold sequence: Drive go=0 for 3 cycles and confirm the current state does
      not change (no spurious transitions).
   d. Repeat reset: Re-assert rst_n=0 mid-sequence to verify the FSM always
      returns to RED regardless of current state.

2. CHECKING STRATEGY
   a. State scoreboard: After each rising clock edge, compare state_out against
      the expected encoded value (RED=00, GREEN=01, YELLOW=10).
   b. Transition assertion: Assert that state advances by exactly one step when
      go=1, and stays constant when go=0.
   c. Reset assertion: Assert that state_out == 2'b00 within one cycle of
      rst_n being de-asserted.
   d. Coverage: Ensure all six directed state transitions are exercised at
      least once during the test run.
"""

_MOCK_FIX_SUGGESTIONS = """\
[MOCK RESPONSE — OpenAI quota exceeded]

Suggested fixes for reported simulation failures:

1. ERROR: state mismatch at cycle 5
   Root cause: The FSM may have transitioned one cycle later than the testbench
   expected because the C++ testbench samples state_out on the rising edge
   before the always_ff block has evaluated. In Verilator the non-blocking
   assignment result is visible one delta after the clock edge.
   Fix: In fsm_tb.cpp, read dut->state_out after calling dut->eval() on the
   rising edge (already done), but ensure the expected-state counter in the
   testbench is incremented *after* sampling, not before.

2. FAIL: output did not match expected RED=00
   Root cause: state_out is driven by `assign state_out = current_state`.
   If the enum typedef resolves differently in Verilator's C++ model the
   numeric mapping can shift.
   Fix: Confirm the Verilator-generated Vtraffic_light_fsm.h encodes
   RED as 0, GREEN as 1, YELLOW as 2. If not, update the state_name()
   lookup table in fsm_tb.cpp to match the generated constants.
"""

# ---------------------------------------------------------------------------
# Load environment variables from .env (OPENAI_API_KEY)
# ---------------------------------------------------------------------------
load_dotenv()

# Paths relative to the repo root (one level above this file's package)
_REPO_ROOT   = pathlib.Path(__file__).resolve().parent.parent
_FSM_SV      = _REPO_ROOT / "rtl" / "fsm.sv"
_SIM_LOG     = _REPO_ROOT / "sim_output" / "sim.log"

# Shared model instance — reused across nodes to avoid repeated initialisation
_llm = ChatOpenAI(
    model="gpt-3.5-turbo",
    temperature=0.2,
    api_key=os.getenv("OPENAI_API_KEY"),
)

# ---------------------------------------------------------------------------
# Node 1 — read_rtl_node
# ---------------------------------------------------------------------------
async def read_rtl_node(state: AgentState) -> AgentState:
    """Read rtl/fsm.sv and store its contents in state['rtl_code']."""
    print("[current_step] read_rtl")

    rtl_path = _FSM_SV
    if not rtl_path.exists():
        raise FileNotFoundError(f"RTL file not found: {rtl_path}")

    rtl_code = rtl_path.read_text(encoding="utf-8")
    print("RTL loaded")

    return {
        **state,
        "rtl_code":     rtl_code,
        "current_step": "read_rtl",
    }


# ---------------------------------------------------------------------------
# Node 2 — generate_uvm_node
# ---------------------------------------------------------------------------
async def generate_uvm_node(state: AgentState) -> AgentState:
    """
    Call gpt-3.5-turbo with the RTL source and ask it to produce a UVM test
    sequence description (stimulus plan + checking strategy as plain text,
    not synthesisable SystemVerilog).
    Falls back to a hardcoded mock response on RateLimitError.
    """
    print("[current_step] generate_uvm")

    rtl_code = state.get("rtl_code", "")
    if not rtl_code:
        raise ValueError("rtl_code is empty — run read_rtl_node first.")

    messages = [
        SystemMessage(content=(
            "You are an expert UVM verification engineer. "
            "Given a piece of RTL code, produce a clear, structured UVM test "
            "sequence description in plain English. "
            "Include: (1) a stimulus plan listing which input sequences to drive "
            "and in what order, and (2) a checking strategy describing what "
            "properties, assertions, or scoreboard checks should be applied. "
            "Do NOT write actual SystemVerilog code — describe the intent only."
        )),
        HumanMessage(content=(
            f"Here is the RTL module to verify:\n\n```systemverilog\n{rtl_code}\n```\n\n"
            "Provide the UVM sequence description."
        )),
    ]

    try:
        response = await _llm.ainvoke(messages)
        uvm_sequences = response.content.strip()
        print(f"[generate_uvm] UVM description generated ({len(uvm_sequences)} chars)")
    except RateLimitError:
        print("[generate_uvm] RateLimitError — using mock UVM response for demo")
        uvm_sequences = _MOCK_UVM_SEQUENCES

    return {
        **state,
        "uvm_sequences": uvm_sequences,
        "current_step":  "generate_uvm",
    }


# ---------------------------------------------------------------------------
# Node 3 — parse_log_node
# ---------------------------------------------------------------------------
async def parse_log_node(state: AgentState) -> AgentState:
    """
    Read sim_output/sim.log (if it exists) and collect every line that
    contains the keywords ERROR, FAIL, or MISMATCH into state['failures'].
    """
    print("[current_step] parse_log")

    _FAILURE_KEYWORDS = ("ERROR", "FAIL", "MISMATCH")
    failures: list[str] = []
    sim_log  = ""

    if _SIM_LOG.exists():
        sim_log = _SIM_LOG.read_text(encoding="utf-8")
        for line in sim_log.splitlines():
            if any(kw in line.upper() for kw in _FAILURE_KEYWORDS):
                failures.append(line.strip())
        print(f"[parse_log] {len(failures)} failure(s) found in sim.log")
    else:
        print(f"[parse_log] {_SIM_LOG} not found — skipping log parse")

    return {
        **state,
        "sim_log":      sim_log,
        "failures":     failures,
        "current_step": "parse_log",
    }


# ---------------------------------------------------------------------------
# Node 4 — suggest_fixes_node
# ---------------------------------------------------------------------------
async def suggest_fixes_node(state: AgentState) -> AgentState:
    """
    If failures were detected, call GPT-4o-mini with the failure list and
    the original RTL to get specific, actionable fix suggestions.
    Skips the LLM call when there are no failures.
    """
    print("[current_step] suggest_fixes")

    failures = state.get("failures", [])

    if not failures:
        print("[suggest_fixes] No failures — skipping LLM call")
        return {
            **state,
            "fix_suggestions": "",
            "current_step":    "suggest_fixes",
        }

    rtl_code        = state.get("rtl_code", "")
    failures_block  = "\n".join(f"  - {f}" for f in failures)

    messages = [
        SystemMessage(content=(
            "You are an expert RTL and UVM debug engineer. "
            "Given simulation failure messages and the original RTL source, "
            "provide specific, actionable suggestions to fix the design or "
            "testbench. Reference line numbers or signal names where possible. "
            "Be concise and prioritise the most likely root causes."
        )),
        HumanMessage(content=(
            f"The simulation produced the following failures:\n{failures_block}\n\n"
            f"Original RTL:\n```systemverilog\n{rtl_code}\n```\n\n"
            "What are the most likely causes and how should they be fixed?"
        )),
    ]

    try:
        response        = await _llm.ainvoke(messages)
        fix_suggestions = response.content.strip()
        print(f"[suggest_fixes] Fix suggestions generated ({len(fix_suggestions)} chars)")
    except RateLimitError:
        print("[suggest_fixes] RateLimitError — using mock fix suggestions for demo")
        fix_suggestions = _MOCK_FIX_SUGGESTIONS

    return {
        **state,
        "fix_suggestions": fix_suggestions,
        "current_step":    "suggest_fixes",
    }
