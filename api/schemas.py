from pydantic import BaseModel


class SimulationRequest(BaseModel):
    use_demo_log: bool = False


class AgentResponse(BaseModel):
    rtl_code:        str
    uvm_sequences:   str
    failures:        list[str]
    fix_suggestions: str
    current_step:    str
    sim_success:     bool
