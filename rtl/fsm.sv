// =============================================================================
// Module:      traffic_light_fsm
// Description: 3-state Mealy FSM modelling a traffic light controller.
//              State advances from RED -> GREEN -> YELLOW -> RED when the
//              go input is asserted.  state_out reflects the current state
//              combinatorially (Mealy output depends on state + input).
//
// Ports:
//   clk       - Clock input (rising-edge triggered)
//   rst_n     - Active-low asynchronous reset; forces state to RED
//   go        - When high, advances to the next state on the rising clock edge
//   state_out - 2-bit encoded current state output
//                 2'b00 = RED
//                 2'b01 = GREEN
//                 2'b10 = YELLOW
// =============================================================================

module traffic_light_fsm (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       go,
    output logic [1:0] state_out
);

    // -------------------------------------------------------------------------
    // State encoding
    // -------------------------------------------------------------------------
    typedef enum logic [1:0] {
        RED    = 2'b00,
        GREEN  = 2'b01,
        YELLOW = 2'b10
    } state_t;

    state_t current_state, next_state;

    // -------------------------------------------------------------------------
    // Sequential block: state register with asynchronous active-low reset
    // -------------------------------------------------------------------------
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            current_state <= RED;
        else
            current_state <= next_state;
    end

    // -------------------------------------------------------------------------
    // Combinational block: next-state logic (Mealy — depends on state + go)
    // -------------------------------------------------------------------------
    always_comb begin
        case (current_state)
            RED:     next_state = go ? GREEN  : RED;
            GREEN:   next_state = go ? YELLOW : GREEN;
            YELLOW:  next_state = go ? RED    : YELLOW;
            default: next_state = RED;
        endcase
    end

    // -------------------------------------------------------------------------
    // Output: directly reflect current state encoding
    // -------------------------------------------------------------------------
    assign state_out = current_state;

endmodule
