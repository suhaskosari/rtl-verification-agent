// =============================================================================
// File:    tb/fsm_tb.cpp
// Purpose: Verilator C++ testbench for traffic_light_fsm
//
// Test plan:
//   - Cycles  0-1  : reset asserted (rst_n=0), go=0
//   - Cycles  2-11 : reset de-asserted (rst_n=1), go=1  -> cycles all states
//   - Cycles 12-19 : go=0, state should hold
//   - Cycle  20    : print SIMULATION COMPLETE and exit
//
// Build (from repo root):
//   verilator --cc --exe --build rtl/fsm.sv tb/fsm_tb.cpp -o sim_output/fsm_sim
//   ./sim_output/fsm_sim
// =============================================================================

#include "Vtraffic_light_fsm.h"   // Verilator-generated model
#include "verilated.h"

#include <cstdio>
#include <cstdint>

// Helper: map 2-bit state encoding to a human-readable name
static const char* state_name(uint8_t s) {
    switch (s) {
        case 0: return "RED   ";
        case 1: return "GREEN ";
        case 2: return "YELLOW";
        default: return "UNKNWN";
    }
}

int main(int argc, char** argv) {
    // Initialise Verilator context (handles +verilator+ flags, coverage, etc.)
    VerilatedContext* ctx = new VerilatedContext;
    ctx->commandArgs(argc, argv);

    // Instantiate the DUT
    Vtraffic_light_fsm* dut = new Vtraffic_light_fsm{ctx};

    // -------------------------------------------------------------------------
    // Simulation variables
    // -------------------------------------------------------------------------
    int  cycle     = 0;
    bool sim_done  = false;

    // Initialise all inputs to known state before first clock edge
    dut->clk    = 0;
    dut->rst_n  = 0;   // start in reset
    dut->go     = 0;

    // -------------------------------------------------------------------------
    // Print header
    // -------------------------------------------------------------------------
    printf("%-8s %-4s %-6s %-4s %-8s %s\n",
           "CYCLE", "CLK", "RST_N", "GO", "STATE", "STATE_NAME");
    printf("-------------------------------------------------------------\n");

    // -------------------------------------------------------------------------
    // Main simulation loop — each iteration = one half clock period
    // We track full cycles via the rising edge (clk 0->1 transition).
    // -------------------------------------------------------------------------
    while (!sim_done) {

        // --- Drive inputs before the clock edge ----------------------------
        if (cycle < 2) {
            dut->rst_n = 0;   // hold reset for first 2 full cycles
            dut->go    = 0;
        } else if (cycle < 12) {
            dut->rst_n = 1;   // release reset
            dut->go    = 1;   // advance state every cycle
        } else {
            dut->rst_n = 1;
            dut->go    = 0;   // hold state
        }

        // --- Rising edge ----------------------------------------------------
        dut->clk = 1;
        dut->eval();

        // Sample outputs on rising edge and print once per full cycle
        printf("CYCLE %-3d: clk=%d rst_n=%d go=%d state_out=%d  -> CYCLE %d: state=%d (%s)\n",
               cycle,
               (int)dut->clk,
               (int)dut->rst_n,
               (int)dut->go,
               (int)dut->state_out,
               cycle,
               (int)dut->state_out,
               state_name(dut->state_out));

        // --- Falling edge ---------------------------------------------------
        dut->clk = 0;
        dut->eval();

        // Advance cycle counter
        ++cycle;

        if (cycle >= 20) {
            sim_done = true;
        }
    }

    printf("-------------------------------------------------------------\n");
    printf("SIMULATION COMPLETE\n");

    // -------------------------------------------------------------------------
    // Cleanup
    // -------------------------------------------------------------------------
    dut->final();
    delete dut;
    delete ctx;

    return 0;
}
