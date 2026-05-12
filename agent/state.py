from typing import TypedDict


class AgentState(TypedDict):
    rtl_code:       str          # Raw SystemVerilog / RTL source code
    uvm_sequences:  str          # Generated UVM sequence text
    sim_log:        str          # Raw simulator output / log
    failures:       list[str]    # Parsed failure messages from sim_log
    fix_suggestions: str         # LLM-generated suggestions for fixing failures
    current_step:   str          # Name of the graph node currently executing
