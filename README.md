# RTL Verification Agent

An AI-powered verification pipeline that reads SystemVerilog RTL, generates UVM test sequence descriptions, parses simulation logs for failures, and suggests targeted fixes — all orchestrated by a LangGraph agent exposed via a FastAPI REST interface.

---

## Architecture

```
 ┌─────────────────────┐
 │  SystemVerilog FSM  │   rtl/fsm.sv
 │  (traffic_light_fsm)│
 └──────────┬──────────┘
            │ verilator --cc --exe --build
 ┌──────────▼──────────┐
 │      Verilator      │   compiles + executes C++ testbench
 │   (C++ testbench)   │   tb/fsm_tb.cpp
 └──────────┬──────────┘
            │ stdout captured
 ┌──────────▼──────────┐
 │      sim.log        │   sim_output/sim.log
 └──────────┬──────────┘
            │
 ┌──────────▼──────────────────────────────────────┐
 │           LangGraph Agent  (4 nodes)            │
 │                                                  │
 │  read_rtl ──► generate_uvm ──► parse_log         │
 │                                    │             │
 │                          failures? │             │
 │                        ┌───────────┴──────────┐  │
 │                       YES                     NO │
 │                        │                      │  │
 │                 suggest_fixes                END │
 │                        │                         │
 │                       END                        │
 └──────────┬───────────────────────────────────────┘
            │ final AgentState
 ┌──────────▼──────────┐
 │       FastAPI       │   POST /run-agent
 │      REST API       │   GET  /sim-log
 └─────────────────────┘   GET  /health
```

---

## Prerequisites

- **Python 3.10+**
- **OpenAI API key** (GPT-4o-mini access)
- **Verilator** *(optional — demo mode works without it)*
  - Linux/macOS: `apt install verilator` or `brew install verilator`
  - Windows: [verilator.org/guide/latest/install.html](https://verilator.org/guide/latest/install.html)

---

## Setup

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Configure environment variables
cp .env.example .env
#    Then open .env and set:  OPENAI_API_KEY=sk-...
```

---

## Running the Demo

The demo seeds `sim_output/sim.log` with synthetic failures and runs the full agent pipeline locally — **no Verilator required**.

```bash
python run_demo.py
```

Expected output:

```
Seeding demo log with test failures...
Demo log written to: sim_output/sim.log

Starting LangGraph agent pipeline...
[current_step] read_rtl
RTL loaded
[current_step] generate_uvm
[current_step] parse_log
[parse_log] 2 failure(s) found in sim.log
[current_step] suggest_fixes

===================================================
FINAL AGENT STATE
===================================================

[current_step]
  suggest_fixes

[rtl_code]  (first 120 chars)
  // === traffic_light_fsm ...

[uvm_sequences]
  ... GPT-generated UVM description ...

[failures]  (2 found)
  • ERROR: state mismatch at cycle 5
  • FAIL: output did not match expected RED=00

[fix_suggestions]
  ... GPT-generated debug suggestions ...

===================================================
=== AGENT RUN COMPLETE ===
===================================================
```

---

## Starting the API

```bash
uvicorn api.main:app --reload --port 8000
```

The server prints its URL on startup:

```
=======================================================
  RTL Verification Agent API is running
  URL : http://127.0.0.1:8000
  Docs: http://127.0.0.1:8000/docs
=======================================================
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/run-agent` | Run the full verification pipeline |
| `GET` | `/sim-log` | Return raw `sim_output/sim.log` as plain text |
| `GET` | `/health` | Liveness check |
| `GET` | `/docs` | Interactive Swagger UI |

### POST /run-agent

**Request body:**

```json
{ "use_demo_log": false }
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `use_demo_log` | `bool` | `false` | `true` → inject synthetic failures and skip Verilator. `false` → run a real Verilator simulation. |

> **Note:** `use_demo_log: true` lets you exercise the full LLM pipeline — UVM generation, failure parsing, and fix suggestions — **without Verilator installed**. This is the recommended first run on any machine.

**Example (demo mode, no Verilator needed):**

```bash
curl -X POST http://127.0.0.1:8000/run-agent \
     -H "Content-Type: application/json" \
     -d '{"use_demo_log": true}'
```

**Response:**

```json
{
  "rtl_code":        "// traffic_light_fsm ...",
  "uvm_sequences":   "UVM Sequence Description: ...",
  "failures":        ["ERROR: state mismatch at cycle 5", "FAIL: ..."],
  "fix_suggestions": "Root cause analysis: ...",
  "current_step":    "suggest_fixes",
  "sim_success":     true
}
```

---

## Project Structure

```
rtl-verification-agent/
├── rtl/
│   └── fsm.sv                # 3-state Mealy FSM (traffic_light_fsm)
├── tb/
│   └── fsm_tb.cpp            # Verilator C++ testbench
├── uvm_gen/
│   └── templates/            # UVM template files (future use)
├── agent/
│   ├── __init__.py
│   ├── state.py              # AgentState TypedDict
│   ├── nodes.py              # 4 LangGraph node functions
│   ├── graph.py              # StateGraph wiring + run_agent()
│   └── tools.py              # Verilator runner + failure injector
├── api/
│   ├── __init__.py
│   ├── schemas.py            # Pydantic request/response models
│   └── main.py               # FastAPI app
├── sim_output/               # Simulator logs (generated at runtime)
├── run_demo.py               # End-to-end demo script
├── requirements.txt
└── .env.example
```
