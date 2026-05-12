from langgraph.graph import StateGraph, END

from agent.state import AgentState
from agent.nodes import (
    read_rtl_node,
    generate_uvm_node,
    parse_log_node,
    suggest_fixes_node,
)

# ---------------------------------------------------------------------------
# Conditional edge: route after parse_log based on whether failures exist
# ---------------------------------------------------------------------------
def _route_after_parse(state: AgentState) -> str:
    """Return the name of the next node after parse_log_node."""
    if state.get("failures"):
        return "suggest_fixes"
    return END


# ---------------------------------------------------------------------------
# Build the graph
# ---------------------------------------------------------------------------
_builder = StateGraph(AgentState)

# Register nodes
_builder.add_node("read_rtl",      read_rtl_node)
_builder.add_node("generate_uvm",  generate_uvm_node)
_builder.add_node("parse_log",     parse_log_node)
_builder.add_node("suggest_fixes", suggest_fixes_node)

# Entry point
_builder.set_entry_point("read_rtl")

# Linear edges
_builder.add_edge("read_rtl",     "generate_uvm")
_builder.add_edge("generate_uvm", "parse_log")

# Conditional branch after parse_log
_builder.add_conditional_edges(
    "parse_log",
    _route_after_parse,
    {
        "suggest_fixes": "suggest_fixes",
        END:             END,
    },
)

# suggest_fixes always terminates
_builder.add_edge("suggest_fixes", END)

# ---------------------------------------------------------------------------
# Compiled graph — import this in api/ or scripts
# ---------------------------------------------------------------------------
app = _builder.compile()


# ---------------------------------------------------------------------------
# Convenience async runner
# ---------------------------------------------------------------------------
async def run_agent() -> AgentState:
    """
    Invoke the compiled graph with a blank initial state and return the
    fully populated final state after all nodes have executed.
    """
    initial_state: AgentState = {
        "rtl_code":        "",
        "uvm_sequences":   "",
        "sim_log":         "",
        "failures":        [],
        "fix_suggestions": "",
        "current_step":    "start",
    }

    final_state: AgentState = await app.ainvoke(initial_state)
    return final_state
