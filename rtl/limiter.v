// Limitatorul de putere VdoC si impartirea bugetului intre AI si CPU.
//
// Puterile sunt fara semn, in 1/16 W. La fiecare `tick` (1 us) se calculeaza un
// buget nou; rezultatul apare odata cu `done`, dupa cel mult 50 de cicluri.
//   seen > SETPOINT : limita = exempt + (min(limita, total) - exempt) * (SETPOINT - exempt) / (seen - exempt)
//   altfel          : limita creste cu RECOVER, pana la MAXW
//   total           = min(cerere, limita, total anterior + RAMP)
module limiter #(
    parameter [15:0] SETPOINT = 16'd11840,   // 740 W
    parameter [15:0] MAXW     = 16'd16800,   // 1050 W
    parameter [15:0] RAMP     = 16'd320,     // 20 W / pas
    parameter [15:0] RECOVER  = 16'd32,      // 2 W / pas
    parameter [15:0] SAFE     = 16'd4800,    // 300 W, fara senzor
    parameter [15:0] START    = 16'd2400,    // 150 W, la pornire
    parameter [2:0]  LOST     = 3'd4         // pasi fara senzor
) (
    input  wire        clk,
    input  wire        rst,
    input  wire        tick,
    input  wire        seen_valid,
    input  wire [15:0] seen,
    input  wire [15:0] exempt,               // consumul decodorului, inclus in cerere
    input  wire [15:0] want_ai,
    input  wire [15:0] want_cpu,
    output reg  [15:0] give_ai,
    output reg  [15:0] give_cpu,
    output reg  [15:0] total,
    output reg         done,
    output wire        failsafe
);
    // Fiecare stare face cel mult o adunare sau o comparatie, ca circuitul sa treaca de 100 MHz.
    localparam IDLE = 4'd0, PREP = 4'd1, OVER = 4'd2, MUL = 4'd3, DIV = 4'd4, SUM = 4'd5, ASK = 4'd6,
               RISE = 4'd7, CAP = 4'd8, POOL = 4'd9, KEEP = 4'd10, FREE = 4'd11, AI = 4'd12,
               REST = 4'd13, OUT = 4'd14;

    reg [3:0]  state;
    reg [15:0] limit, ask_ai, ask_cpu, ex, meas, held;
    reg        valid, hot, dim;
    reg [2:0]  missing;
    reg [15:0] num_a, num_b, den;
    reg [31:0] quot;
    reg [15:0] rem;
    reg [5:0]  count;
    reg [16:0] asked, ramped, grown;
    reg [15:0] roof, next_total, pool, keep, free, part_ai, rest;

    assign failsafe = (missing >= LOST);

    function [15:0] min2(input [15:0] a, input [15:0] b);
        min2 = (a < b) ? a : b;
    endfunction

    wire [16:0] trial = {rem, quot[31]};
    wire [17:0] diff  = {1'b0, trial} - {2'b00, den};
    wire        fits  = !diff[17];

    always @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;  limit <= MAXW;  total <= START;  missing <= 3'd0;
            give_ai <= 16'd0;  give_cpu <= 16'd0;
        end else case (state)
            IDLE: if (tick) begin
                ask_ai <= want_ai;  ask_cpu <= want_cpu;  ex <= exempt;
                meas <= seen;  valid <= seen_valid;
                hot <= (seen > SETPOINT);  dim <= (exempt < SETPOINT);
                held  <= min2(limit, total);
                grown <= {1'b0, limit} + {1'b0, RECOVER};
                state <= PREP;
            end
            PREP: if (!valid) begin
                if (!failsafe) missing <= missing + 3'd1;
                state <= ASK;
            end else begin
                missing <= 3'd0;
                if (hot && dim) state <= OVER;
                else begin
                    limit <= (grown > {1'b0, MAXW}) ? MAXW : grown[15:0];
                    state <= ASK;
                end
            end
            OVER: begin                      // aici seen > SETPOINT > exempt, deci den > 0
                num_a <= (held > ex) ? held - ex : 16'd0;
                num_b <= SETPOINT - ex;
                den   <= meas - ex;
                state <= MUL;
            end
            MUL: begin
                quot <= num_a * num_b;  rem <= 16'd0;  count <= 6'd32;  state <= DIV;
            end
            DIV: begin                       // impartire cu cate un bit pe ciclu
                rem   <= fits ? diff[15:0] : trial[15:0];
                quot  <= {quot[30:0], fits};
                count <= count - 6'd1;
                if (count == 6'd1) state <= SUM;
            end
            SUM: begin
                limit <= quot[15:0] + ex;  state <= ASK;
            end
            ASK: begin
                asked  <= {1'b0, ask_ai} + {1'b0, ask_cpu};
                ramped <= {1'b0, total} + {1'b0, RAMP};
                roof   <= (failsafe && limit > SAFE) ? SAFE : limit;
                state  <= RISE;
            end
            RISE: begin                      // cererea totala, oprita la 16 biti
                asked <= (asked[16] || asked[15:0] > 16'hFFFF - ex) ? 17'h0FFFF : asked + {1'b0, ex};
                next_total <= (ramped < {1'b0, roof}) ? ramped[15:0] : roof;
                state <= CAP;
            end
            CAP: begin
                next_total <= min2(next_total, asked[15:0]);  state <= POOL;
            end
            // bugetul fara consumul exceptat, din care fiecare are garantata jumatate
            POOL: begin
                pool <= (next_total > ex) ? next_total - ex : 16'd0;  state <= KEEP;
            end
            KEEP: begin
                keep <= min2(ask_cpu, pool >> 1);  state <= FREE;
            end
            FREE: begin
                free <= pool - keep;  state <= AI;
            end
            AI: begin
                part_ai <= min2(ask_ai, free);  state <= REST;
            end
            REST: begin
                rest <= pool - part_ai;  state <= OUT;
            end
            default: begin
                give_ai  <= part_ai;
                give_cpu <= min2(ask_cpu, rest);
                total    <= next_total;
                done     <= 1'b1;
                state    <= IDLE;
            end
        endcase
    end

`ifdef FORMAL
    // Demonstrate de rtl/limiter.sby pentru orice intrari (H15f).
    reg past = 1'b0;
    always @(posedge clk) past <= 1'b1;
    always @(*) if (!past) assume (rst);
    wire [16:0] given = {1'b0, give_ai} + {1'b0, give_cpu};
    reg [15:0] old_total;                    // totalul pasului anterior
    reg        blind;                        // pasul s-a calculat fara senzor
    always @(posedge clk) begin
        if (state == OUT) begin old_total <= total;  blind <= failsafe; end
        if (rst) begin old_total <= START;  blind <= 1'b0; end
    end
    always @(posedge clk) if (past) begin
        assert (state <= OUT);
        assert (missing <= LOST);
        if (state == RISE || state >= CAP) begin
            assert (ramped == {1'b0, total} + {1'b0, RAMP});
            if (failsafe) assert (roof <= SAFE);
        end
        if (state >= CAP) begin
            assert ({1'b0, next_total} <= {1'b0, total} + {1'b0, RAMP});
            if (failsafe) assert (next_total <= SAFE);
        end
        if (state >= KEEP) assert (pool <= next_total);
        if (state >= FREE) assert (keep <= pool);
        if (state == AI) assert (free <= pool);
        if (state >= REST) assert (part_ai <= pool);
        if (state == OUT) assert ({1'b0, part_ai} + {1'b0, rest} == {1'b0, pool});
        if (done) begin
            assert (given <= {1'b0, total});                              // suma bugetelor
            assert ({1'b0, total} <= {1'b0, old_total} + {1'b0, RAMP});   // rampa
            if (blind) assert (total <= SAFE);                            // fara senzor
        end
        cover (done && give_ai != 0 && give_cpu != 0 && total > START + RAMP);
        cover (done && blind);
    end
`endif
endmodule
