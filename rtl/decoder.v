// Decodor Union-Find distribuit pentru codul de suprafata rotit (un tip de eroare).
//
// Cate o unitate pentru fiecare masuratoare: V = R * (D*D-1)/2. Aceeasi numerotare
// a varfurilor si a muchiilor ca in sim/decoder.py. Un pas de crestere:
//   CONV  paritatea urca pe arbore, de la frunze la radacina;
//   CAST  radacina anunta grupul daca este impar si nu atinge marginea;
//   GROW  grupurile anuntate cresc cu o jumatate de muchie;
//   MARK, FLOOD  eticheta minima se raspandeste pe muchiile pline si reface arborele.
// Cand nu mai exista grupuri active, paritatile din CONV sunt chiar corectia.
// Idee inrudita: Helios (Liyanage si altii, 2023).
module decoder_core #(
    parameter D = 5,
    parameter R = 10,
    parameter N = (D*D-1)/2,
    parameter V = R*N,
    parameter S = D*D+N,                    // muchii pe ciclu: date, apoi masurare
    parameter LW = $clog2(V)+1
) (
    input  wire           clk,
    input  wire           rst,
    input  wire           in_valid,         // cate un ciclu de masurare, R la rand
    input  wire [N-1:0]   in_syn,
    output wire           ready,
    output reg            done,
    output wire [R*S-1:0] fix,              // valabile cat timp ready, pana la fereastra noua
    output wire [R*S-1:0] full
);
    localparam H = (D+1)/2;
    localparam IDLE = 3'd0, PRE = 3'd1, CONV = 3'd2, CAST = 3'd3, GROW = 3'd4, MARK = 3'd5, FLOOD = 3'd6;
    localparam [3:0] QUIET = 4'd10;         // o tura de 6 directii plus intarzierea benzii

    reg [2:0]  state;
    reg [5:0]  dir;                         // directia citita in FLOOD, one-hot
    reg [3:0]  quiet;
    reg [$clog2(R+1)-1:0] row;
    reg        all_done, all_known, or_bad, any_chg;

    wire [V-1:0]    up_done, sub, act, known, bad, chg;
    wire [6*V-1:0]  par;                    // parintele, one-hot
    wire [LW*V-1:0] lab;

    assign ready = (state == IDLE);
    wire load = ready && in_valid;

    always @(posedge clk) begin
        done      <= 1'b0;
        dir       <= {dir[4:0], dir[5]};
        all_done  <= (state == CONV) && (&up_done);
        all_known <= (state == CAST) && (&known);
        or_bad    <= |bad;
        any_chg   <= |chg;
        quiet     <= (state != FLOOD || any_chg) ? 4'd0 : quiet + 4'd1;
        case (state)
            IDLE:  if (in_valid) begin
                       row <= row + 1'b1;
                       if (row == R-1) begin row <= 0; state <= PRE; end
                   end
            PRE:   state <= CONV;
            CONV:  if (all_done) begin
                       state <= or_bad ? CAST : IDLE;
                       done  <= !or_bad;
                   end
            CAST:  if (all_known) state <= GROW;
            GROW:  state <= MARK;
            MARK:  state <= FLOOD;
            FLOOD: if (quiet == QUIET) state <= PRE;
            default: state <= IDLE;
        endcase
        if (rst) begin state <= IDLE; row <= 0; dir <= 6'd1; done <= 1'b0; end
    end

    wire clear = load && (row == 0);
    wire is_pre = (state == PRE), is_conv = (state == CONV), is_cast = (state == CAST),
         is_grow = (state == GROW), is_mark = (state == MARK);
    reg  is_flood, is_flood2;
    always @(posedge clk) begin is_flood <= (state == MARK) || (state == FLOOD && quiet != QUIET);
                                is_flood2 <= is_flood; end

    genvar t, r, c, k;
    generate
    // Muchii: 0, 1 sau 2 jumatati crescute
    for (t = 0; t < R; t = t + 1) begin : te
        for (r = 0; r < D; r = r + 1) begin : re
            for (c = 0; c < D; c = c + 1) begin : ce
                localparam E  = t*S + r*D + c;
                localparam EV = ((r + c) % 2 == 0);
                localparam UJ = EV ? c : c+1;           // verificarea de sus (r, UJ)
                localparam LJ = EV ? c+1 : c;           // verificarea de jos (r+1, LJ)
                localparam UP = t*N + (r-1)*H + UJ/2;
                localparam LO = t*N + r*H + LJ/2;
                wire a, b, fa, fb;
                if (r >= 1) begin : u
                    assign a  = act[UP];
                    assign fa = sub[UP] & par[6*UP + (EV ? 3 : 2)];
                end else begin : u
                    assign a = 1'b0;  assign fa = 1'b0;
                end
                if (r + 1 <= D-1) begin : l
                    assign b  = act[LO];
                    assign fb = sub[LO] & par[6*LO + (EV ? 0 : 1)];
                end else begin : l
                    assign b = 1'b0;  assign fb = 1'b0;
                end
                edge_cell cell_i (.clk(clk), .clear(clear), .grow(is_grow), .a(a), .b(b), .full(full[E]));
                if (r == 0)        assign fix[E] = tv[t].kv[(LO - t*N)].exit_fix[c % 2 == LJ % 2 ? 1 : 0];
                else if (r == D-1) assign fix[E] = tv[t].kv[(UP - t*N)].exit_fix[c % 2 == UJ % 2 ? 1 : 0];
                else               assign fix[E] = fa | fb;
            end
        end
        for (k = 0; k < N; k = k + 1) begin : me
            localparam E = t*S + D*D + k;
            if (t + 1 < R) begin : m
                edge_cell cell_i (.clk(clk), .clear(clear), .grow(is_grow), .a(act[t*N+k]),
                                  .b(act[(t+1)*N+k]), .full(full[E]));
                assign fix[E] = (sub[t*N+k] & par[6*(t*N+k)+5]) | (sub[(t+1)*N+k] & par[6*((t+1)*N+k)+4]);
            end else begin : m
                assign full[E] = 1'b0;  assign fix[E] = 1'b0;
            end
        end
    end

    // Unitati. Directii: 0 sus-stanga, 1 sus-dreapta, 2 jos-stanga, 3 jos-dreapta, 4 ciclul anterior, 5 urmatorul
    for (t = 0; t < R; t = t + 1) begin : tv
        for (k = 0; k < N; k = k + 1) begin : kv
            localparam I  = k/H + 1;
            localparam J  = 2*(k%H) + (I%2);
            localparam ME = t*N + k;
            localparam [LW-2:0] ID = ME;
            localparam TOP = (I == 1), BOT = (I == D-1);
            wire [5:0] link, nd, ns, na, nk, child;      // link: muchie plina spre un vecin real
            wire [6*LW-1:0] nl;
            wire [1:0] out;                              // muchii pline spre margine: stanga, dreapta
            wire [1:0] exit_fix;
            for (c = 0; c < 6; c = c + 1) begin : dn
                localparam CC = J - 1 + (c % 2);         // coloana qubitului, pentru directiile 0-3
                localparam RR = (c < 2) ? I-1 : I;
                localparam DOK = (c < 4) && (CC >= 0) && (CC < D);
                localparam BORDER = DOK && ((c < 2) ? TOP : BOT);
                localparam REAL = (c < 4) ? (DOK && !BORDER) : (c == 4) ? (t > 0) : (t + 1 < R);
                localparam NI = (c < 2) ? I-1 : I+1;
                localparam NJ = J - 1 + 2*(c % 2);
                localparam NB = (c < 4) ? t*N + (NI-1)*H + NJ/2 : (c == 4) ? ME - N : ME + N;
                localparam ED = (c < 4) ? t*S + RR*D + CC : (c == 4) ? (t-1)*S + D*D + k : t*S + D*D + k;
                localparam OP = (c < 4) ? 3 - c : 9 - c;
                if (REAL) begin : g
                    assign link[c]  = full[ED];
                    assign child[c] = par[6*NB + OP];
                    assign nd[c] = up_done[NB];
                    assign ns[c] = sub[NB];
                    assign na[c] = act[NB];
                    assign nk[c] = known[NB];
                    assign nl[LW*c +: LW] = lab[LW*NB +: LW];
                end else begin : g
                    assign link[c] = 1'b0;  assign child[c] = 1'b0;  assign nd[c] = 1'b1;
                    assign ns[c] = 1'b0;    assign na[c] = 1'b0;     assign nk[c] = 1'b0;
                    assign nl[LW*c +: LW] = {LW{1'b0}};
                end
                if (BORDER)                         assign out[c % 2] = full[ED];
                else if ((c < 2) ? TOP : (BOT && !TOP && c < 4)) assign out[c % 2] = 1'b0;
            end
            if (!TOP && !BOT) assign out = 2'b00;

            reg          hot, dn_r, sub_r, act_r, kn_r, chg_r, cand;
            reg [5:0]    par_r, cdir;
            reg [LW-1:0] lab_r, clab;
            integer q;
            reg [LW-1:0] mux;
            always @* begin
                mux = {LW{1'b0}};
                for (q = 0; q < 6; q = q + 1) mux = mux | ({LW{dir[q]}} & nl[LW*q +: LW]);
            end
            wire root = (par_r == 6'd0);
            wire bord = |out;
            wire less = is_flood2 && cand && (clab < lab_r);
            assign up_done[ME] = dn_r;   assign sub[ME] = sub_r;   assign act[ME] = act_r;
            assign known[ME] = kn_r;     assign chg[ME] = chg_r;   assign par[6*ME +: 6] = par_r;
            assign lab[LW*ME +: LW] = lab_r;
            assign bad[ME] = root & sub_r & ~bord;
            assign exit_fix[0] = root & sub_r & out[0];
            assign exit_fix[1] = root & sub_r & out[1] & ~out[0];

            always @(posedge clk) begin
                // incarcarea sindromului
                if (load) begin
                    if (row == t) hot <= in_syn[k];
                end
                // paritatea subarborelui
                if (is_pre) dn_r <= 1'b0;
                else if (is_conv && !dn_r && &(~child | nd)) begin
                    dn_r  <= 1'b1;
                    sub_r <= hot ^ (^(child & ns));
                end
                // anuntul radacinii
                if (is_pre) begin act_r <= 1'b0; kn_r <= 1'b0; end
                else if (is_cast) begin
                    act_r <= root ? bad[ME] : |(par_r & na);
                    kn_r  <= root ? 1'b1    : |(par_r & nk);
                end
                // etichete: marginea are prioritate, apoi numarul mai mic
                cand  <= |(dir & link);
                clab  <= mux;
                cdir  <= dir;
                chg_r <= less;
                if (less) begin lab_r <= clab; par_r <= cdir; end
                if (is_mark && bord && {1'b0, ID} < lab_r) begin lab_r <= {1'b0, ID}; par_r <= 6'd0; end
                if (clear) begin lab_r <= {1'b1, ID}; par_r <= 6'd0; sub_r <= 1'b0; end
            end
        end
    end
    endgenerate
endmodule

module edge_cell (input wire clk, input wire clear, input wire grow, input wire a, input wire b, output wire full);
    reg [1:0] s;
    assign full = s[1];
    always @(posedge clk)
        if (clear) s <= 2'd0;
        else if (grow && !s[1]) begin
            if ((a && b) || (s[0] && (a || b))) s <= 2'd2;
            else if (a || b) s <= 2'd1;
        end
endmodule

// Varianta cu pini putini: corectia qubitilor de date, adunata pe toata fereastra.
module decoder #(parameter D = 5, parameter R = 10, parameter N = (D*D-1)/2, parameter S = D*D+N) (
    input  wire         clk, rst, in_valid,
    input  wire [N-1:0] in_syn,
    output wire         ready,
    output reg          done,
    output reg [D*D-1:0] corr
);
    wire [R*S-1:0] fix, full;
    wire           core_done;
    decoder_core #(.D(D), .R(R)) core (.clk(clk), .rst(rst), .in_valid(in_valid), .in_syn(in_syn),
                                       .ready(ready), .done(core_done), .fix(fix), .full(full));
    integer t, q;
    reg [D*D-1:0] x;
    always @* begin
        x = {D*D{1'b0}};
        for (t = 0; t < R; t = t + 1)
            for (q = 0; q < D*D; q = q + 1) x[q] = x[q] ^ fix[t*S + q];
    end
    always @(posedge clk) begin
        done <= core_done && !rst;
        if (core_done) corr <= x;
    end
endmodule
