import pathlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from api.schemas import SimulationRequest, AgentResponse
from agent.graph import run_agent
from agent.tools import inject_test_failures, run_verilator_simulation

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
app = FastAPI(
    title="RTL Verification Agent",
    version="1.0.0",
    description="LangGraph-powered agent that generates UVM sequences and diagnoses RTL simulation failures.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_SIM_LOG = pathlib.Path(__file__).resolve().parent.parent / "sim_output" / "sim.log"


# ---------------------------------------------------------------------------
# Startup message
# ---------------------------------------------------------------------------
@app.on_event("startup")
async def _startup() -> None:
    print("=" * 55)
    print("  RTL Verification Agent API is running")
    print("  URL : http://127.0.0.1:8000")
    print("  Docs: http://127.0.0.1:8000/docs")
    print("=" * 55)


# ---------------------------------------------------------------------------
# POST /run-agent
# ---------------------------------------------------------------------------
@app.post("/run-agent", response_model=AgentResponse)
async def run_agent_endpoint(request: SimulationRequest) -> AgentResponse:
    """
    Run the full LangGraph verification pipeline.

    - use_demo_log=false (default): execute a real Verilator simulation first.
    - use_demo_log=true: skip Verilator and inject synthetic failures so the
      LLM debug path can be exercised without a simulator installed.
    """
    sim_success: bool = True

    if request.use_demo_log:
        inject_test_failures()
    else:
        result      = run_verilator_simulation()
        sim_success = result["success"]

    final_state = await run_agent()

    return AgentResponse(
        rtl_code        = final_state.get("rtl_code",        ""),
        uvm_sequences   = final_state.get("uvm_sequences",   ""),
        failures        = final_state.get("failures",        []),
        fix_suggestions = final_state.get("fix_suggestions", ""),
        current_step    = final_state.get("current_step",    ""),
        sim_success     = sim_success,
    )


# ---------------------------------------------------------------------------
# GET /sim-log
# ---------------------------------------------------------------------------
@app.get("/sim-log", response_class=PlainTextResponse)
async def get_sim_log() -> str:
    """Return the raw contents of sim_output/sim.log as plain text."""
    if _SIM_LOG.exists():
        return _SIM_LOG.read_text(encoding="utf-8")
    return "No log found"


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------
@app.get("/health")
async def health() -> dict:
    """Liveness check."""
    return {"status": "ok", "agent": "RTL Verification Agent v1.0"}
