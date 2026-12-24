// Decodor Union-Find compact: un singur motor, starea in memorii.
//
// Toate muchiile unui varf cresc impreuna, deci starea unei muchii este suma contoarelor g ale
// capetelor ei: muchia este plina cand g(a) + g(b) >= 2, iar spre margine cand g(a) = 2.
//   LD      scrie starea initiala, cate un varf pe ciclu de ceas;
//   G*      fiecare varf din lista F al unui grup activ creste; muchiile noi merg in lista E;
//   U*      unirea grupurilor de pe muchiile noi (Union-Find dupa rang);
//   B*, Q*  arborele de acoperire, in latime, pornind intai de la margine;
//   P*      decojirea de la frunze; corectiile ies una cate una.
// Adresa unui varf este {t, i-1, h}, cu j = 2h + (i impar).
module decoder_compact #(
    parameter D = 5,
    parameter R = 10,
    parameter N = (D*D-1)/2,
    parameter H = (D+1)/2,
    parameter TW = $clog2(R),
    parameter IW = $clog2(D-1),
    parameter HW = $clog2(H),
    parameter AW = TW+IW+HW
) (
    input  wire          clk, rst,
    input  wire          in_valid,          // un ciclu de masurare, cand ready
    input  wire [N-1:0]  in_syn,
    output wire          ready,
    output reg           done,
    output reg           fix_valid,         // corectie: muchia din directia fix_dir a varfului fix_v
    output reg  [AW-1:0] fix_v,
    output reg  [2:0]    fix_dir
);
    localparam [4:0] IDLE = 0, LD = 1, GF = 2, GV = 3, GC = 4, GX = 5, GE = 6, UF = 7, UV = 8, UA = 9, UN = 10,
                     UB = 11, BS = 12, BV = 13, BT = 14, QR = 15, QV = 16, QX = 17, QP = 18, PR = 19, PV = 20,
                     PX = 21, PW = 22;
    localparam KW = 3;                       // rangul: cel mult 7, deci grupuri de peste 128 de varfuri
    localparam PW_ = AW + KW + 4;            // {membru, radacina, impar, margine, rang, parinte}

    reg [4:0]    state;
    reg [N-1:0]  syn;
    reg [TW-1:0] lt;  reg [IW-1:0] li;  reg [HW-1:0] lh;
    reg [AW-1:0] v, ra, cur;
    reg [1:0]    gv, step;
    reg [5:0]    mask;
    reg          edge_new, first, a_odd, a_bord;
    reg [KW-1:0] a_rank;
    reg [AW:0]   f_n, f_rd, f_wr, e_n, e_rd, nact, nhot, nb, s_rd, qh, qt;
    reg          s_border;
    reg [2:0]    vdir;
    reg [11:0]   ngr;

    // ---- memorii cu citire sincrona ----
    (* ram_style = "block" *) reg [PW_-1:0]  mp [0:(1<<AW)-1];
    (* ram_style = "block" *) reg [2:0]      mg0 [0:(1<<AW)-1] /*verilator public_flat_rd*/;
    (* ram_style = "block" *) reg [2:0]      mg1 [0:(1<<AW)-1];
    (* ram_style = "block" *) reg [AW+4:0]   mf [0:(1<<AW)-1];   // lista F, apoi coada Q
    (* ram_style = "block" *) reg [AW+6:0]   me [0:(1<<AW)-1];
    (* ram_style = "block" *) reg [AW-1:0]   ms [0:(2<<AW)-1];   // varfurile aprinse; de la capat, iesirile
    (* ram_style = "block" *) reg            mx [0:(1<<AW)-1];
    reg [PW_-1:0] pq, pd;  reg [2:0] g0q, g1q, gd;  reg [AW+4:0] fq, fd;  reg [AW+6:0] eq, ed;
    reg [AW-1:0]  sq, sd;  reg xq, xd;
    reg [AW-1:0]  pa, pwa, g0a, g1a, gwa, fa, fwa, ea, ewa, xa, xwa;  reg [AW:0] sa, swa;
    reg           pw, gw, fw, ew, sw, xw;
    always @(posedge clk) begin
        if (pw) mp[pwa] <= pd;                         pq  <= mp[pa];
        if (gw) begin mg0[gwa] <= gd; mg1[gwa] <= gd; end
        g0q <= mg0[g0a];                               g1q <= mg1[g1a];
        if (fw) mf[fwa] <= fd;                         fq  <= mf[fa];
        if (ew) me[ewa] <= ed;                         eq  <= me[ea];
        if (sw) ms[swa] <= sd;                         sq  <= ms[sa];
        if (xw) mx[xwa] <= xd;                         xq  <= mx[xa];
    end
    wire          p_mem = pq[PW_-1], p_root = pq[PW_-2], p_odd = pq[PW_-3], p_bord = pq[PW_-4];
    wire [KW-1:0] p_rank = pq[AW +: KW];
    wire [AW-1:0] p_par = pq[AW-1:0];

    // ---- vecinii varfului v ----
    wire [TW-1:0] vt = v[AW-1 -: TW];
    wire [IW-1:0] vi = v[HW +: IW];
    wire [HW-1:0] vh = v[HW-1:0];
    wire odd_row = !vi[0];
    wire top_row = (vi == 0), bot_row = (vi == D-2);
    wire lft = odd_row || (vh != 0), rgt = !(odd_row && vh == H-1);
    wire [5:0] near = {vt != R-1, vt != 0, rgt && !bot_row, lft && !bot_row, rgt && !top_row, lft && !top_row};
    function [AW-1:0] nbr(input [2:0] k);
        case (k)
            3'd0: nbr = {vt, vi - 1'b1, odd_row ? vh : vh - 1'b1};
            3'd1: nbr = {vt, vi - 1'b1, odd_row ? vh + 1'b1 : vh};
            3'd2: nbr = {vt, vi + 1'b1, odd_row ? vh : vh - 1'b1};
            3'd3: nbr = {vt, vi + 1'b1, odd_row ? vh + 1'b1 : vh};
            3'd4: nbr = {vt - 1'b1, vi, vh};
            default: nbr = {vt + 1'b1, vi, vh};
        endcase
    endfunction
    function [2:0] opp(input [2:0] k);
        opp = k[2] ? {2'b10, !k[0]} : {1'b0, ~k[1:0]};
    endfunction
    reg [2:0] low;                                     // cea mai mica directie ramasa
    always @* begin
        casez (mask)
            6'b?????1: low = 0;  6'b????10: low = 1;  6'b???100: low = 2;
            6'b??1000: low = 3;  6'b?10000: low = 4;  default: low = 5;
        endcase
    end
    wire [5:0]    rest = mask & (mask - 1'b1);
    wire [AW-1:0] w = nbr(state == PX ? vdir : low);
    wire          a_act = a_odd && !a_bord, p_act = p_odd && !p_bord;
    wire          m_odd = a_odd ^ p_odd, m_bord = a_bord | p_bord, m_act = m_odd && !m_bord;
    wire          a_wins = (a_rank >= p_rank);
    wire [AW-1:0] lv = {lt, li, lh};
    wire          last_h = (lh == H-1), last_i = (li == D-2);
    wire          s_end = s_border ? (s_rd == nb) : (s_rd == nhot);

    wire          more = (f_rd < f_n);

    assign ready = (state == IDLE);

    // muchie noua: suma ajunge exact la 2; in arbore: muchie plina spre un varf nevizitat
    function hit(input [2:0] g, input grow, input [1:0] me_g);
        hit = grow ? ({1'b0, me_g} + {1'b0, g[1:0]} == 3'd2) : (!g[2] && ({1'b0, me_g} + {1'b0, g[1:0]} >= 3'd2));
    endfunction
    wire       growing = (state == GX);
    wire [1:0] hits = {hit(g1q, growing, gv), hit(g0q, growing, gv)};

    // ---- adresele si scrierile ----
    always @* begin
        pa = p_par;  g0a = nbr({step, 1'b0});  g1a = nbr({step, 1'b1});
        fa = f_rd[AW-1:0];  ea = e_rd[AW-1:0];  xa = w;
        sa = s_border ? ~s_rd : s_rd;
        pw = 0; pwa = ra; pd = {1'b1, 1'b1, a_odd, a_bord, a_rank, ra};
        gw = 0; gwa = v;  gd = {1'b0, gv};
        fw = 0; fwa = f_wr[AW-1:0]; fd = {5'd0, v};
        ew = 0; ewa = e_n[AW-1:0];  ed = {edge_new, mask, v};
        sw = 0; swa = nhot; sd = lv;
        xw = 0; xwa = w;  xd = !xq;
        case (state)
            LD: begin
                pw = 1; pwa = lv; pd = {syn[0], 1'b1, syn[0], 1'b0, {KW{1'b0}}, lv};
                gw = 1; gwa = lv; gd = 3'd0;
                xw = 1; xwa = lv; xd = syn[0];
                fw = syn[0]; fwa = nhot[AW-1:0]; fd = {5'd0, lv};
                sw = syn[0];
            end
            GV: begin pa = fq[AW-1:0]; g0a = fq[AW-1:0]; end
            GC: if (p_root && !p_act) fw = 1;                      // grup inactiv: varful ramane in lista
            GX: if (step == 0) begin gw = 1; fw = !gv[1]; end
            GE: ew = edge_new || (mask != 0);
            UV: pa = eq[AW-1:0];
            UN: begin
                pa = w;
                if (edge_new) begin sw = 1; swa = ~nb; sd = v; end
                else if (mask == 0) pw = 1;
            end
            UB: if (!p_mem) begin
                    pw = 1; pwa = cur; pd = {4'b1000, {KW{1'b0}}, ra};
                    fw = 1; fd = {5'd0, cur};
                end else if (cur != ra && p_root) begin
                    pw = 1; pwa = a_wins ? cur : ra;
                    pd = {4'b1000, {KW{1'b0}}, a_wins ? ra : cur};
                end
            BV: g0a = sq;
            BT: if (!g0q[2]) begin
                    gw = 1; gd = {1'b1, g0q[1:0]};
                    fw = 1; fwa = qt[AW-1:0]; fd = {s_border ? 3'd6 : 3'd7, g0q[1:0], v};
                end
            QP: if (mask != 0) begin
                    gw = 1; gwa = w; gd = {1'b1, ngr[2*low +: 2]};
                    fw = 1; fwa = qt[AW-1:0]; fd = {opp(low), ngr[2*low +: 2], w};
                end
            PV: xa = fq[AW-1:0];
            PW: begin xw = 1; xwa = cur; end
            default: ;
        endcase
        if (state == QR || state == QX || state == QP) fa = qh[AW-1:0];
        if (state == PR || state == PV || state == PX || state == PW) fa = qt[AW-1:0];
    end

    // ---- controlul ----
    always @(posedge clk) begin
        done <= 1'b0;  fix_valid <= 1'b0;
        case (state)
            IDLE: if (in_valid) begin
                syn <= in_syn;  state <= LD;
                if (lt == 0) begin nhot <= 0; nb <= 0; end
            end
            LD: begin
                syn <= syn >> 1;
                nhot <= nhot + syn[0];
                lh <= last_h ? {HW{1'b0}} : lh + 1'b1;
                if (last_h) li <= last_i ? {IW{1'b0}} : li + 1'b1;
                if (last_h && last_i) begin
                    lt <= (lt == R-1) ? {TW{1'b0}} : lt + 1'b1;
                    state <= (lt == R-1) ? UF : IDLE;      // UF decide daca exista grupuri active
                end
                nact <= nhot + syn[0];  f_wr <= nhot + syn[0];  e_n <= 0;  e_rd <= 0;
            end
            // cresterea
            GF: state <= GV;
            GV: begin v <= fq[AW-1:0]; f_rd <= f_rd + 1'b1; first <= 1; state <= GC; end   // F se citeste in avans
            GC: begin
                first <= 0;
                if (first) gv <= g0q[1:0];
                if (p_root) begin
                    if (p_act) begin gv <= (first ? g0q[1:0] : gv) + 1'b1; step <= 0; state <= GX; end
                    else begin f_wr <= f_wr + 1'b1; state <= more ? GV : UF; end
                end
            end
            GX: begin
                step <= step + 1'b1;
                if (step == 0 && !gv[1]) f_wr <= f_wr + 1'b1;
                if (step != 0) mask[2*(step-1) +: 2] <= hits & near[2*(step-1) +: 2];
                edge_new <= gv[1] && (top_row || bot_row);
                if (step == 3) state <= GE;
            end
            GE: begin
                if (edge_new || mask != 0) e_n <= e_n + 1'b1;
                state <= more ? GV : UF;
            end
            // unirea
            UF: if (e_rd == e_n) begin
                    e_n <= 0; e_rd <= 0;
                    if (nact == 0) begin s_border <= 1; s_rd <= 0; qh <= 0; qt <= 0; state <= BS; end
                    else begin f_n <= f_wr; f_rd <= 0; f_wr <= 0; state <= GF; end
                end else state <= UV;
            UV: begin v <= eq[AW-1:0]; {edge_new, mask} <= eq[AW+6:AW]; ra <= eq[AW-1:0]; state <= UA; end
            UA: if (p_root) begin a_odd <= p_odd; a_bord <= p_bord; a_rank <= p_rank; state <= UN; end
                else ra <= p_par;
            UN: if (edge_new) begin
                    edge_new <= 0; a_bord <= 1; nb <= nb + 1'b1;
                    if (a_act) nact <= nact - 1'b1;
                end else if (mask != 0) begin cur <= w; mask <= rest; state <= UB; end
                else begin e_rd <= e_rd + 1'b1; state <= UF; end
            UB: if (!p_mem) begin
                    f_wr <= f_wr + 1'b1;  if (a_rank == 0) a_rank <= 1;  state <= UN;
                end else if (cur == ra) state <= UN;
                else if (!p_root) cur <= p_par;
                else begin
                    if (a_wins) begin if (a_rank == p_rank && !(&a_rank)) a_rank <= a_rank + 1'b1; end
                    else begin ra <= cur; a_rank <= p_rank; end
                    a_odd <= m_odd; a_bord <= m_bord;
                    nact <= nact + m_act - a_act - p_act;
                    state <= UN;
                end
            // arborele
            BS: if (s_end) begin
                    if (s_border) begin s_border <= 0; s_rd <= 0; end
                    else if (qt == 0) begin done <= 1; state <= IDLE; end
                    else begin qt <= qt - 1'b1; state <= PR; end
                end else begin s_rd <= s_rd + 1'b1; state <= BV; end
            BV: begin v <= sq; state <= BT; end
            BT: if (g0q[2]) state <= BS; else begin qt <= qt + 1'b1; state <= QR; end
            QR: state <= QV;
            QV: begin v <= fq[AW-1:0]; gv <= fq[AW+1:AW]; qh <= qh + 1'b1; step <= 0; state <= QX; end
            QX: begin
                step <= step + 1'b1;
                if (step != 0) begin
                    mask[2*(step-1) +: 2] <= hits & near[2*(step-1) +: 2];
                    ngr[4*(step-1) +: 4]  <= {g1q[1:0], g0q[1:0]};
                end
                if (step == 3) state <= QP;
            end
            QP: if (mask != 0) begin qt <= qt + 1'b1; mask <= rest; end
                else state <= (qh == qt) ? BS : QV;
            // decojirea
            PR: begin state <= PV; qt <= qt - 1'b1; end
            PV: begin v <= fq[AW-1:0]; vdir <= fq[AW+4:AW+2]; state <= PX; end
            PX: begin
                cur <= w;
                fix_v <= v;  fix_dir <= (vdir == 3'd6) ? (top_row ? 3'd0 : 3'd3) : vdir;
                fix_valid <= xq && (vdir != 3'd7);
                if (xq && vdir < 3'd6) state <= PW;
                else if (qt[AW]) begin done <= 1; state <= IDLE; end
                else begin qt <= qt - 1'b1; state <= PV; end
            end
            PW: if (qt[AW]) begin done <= 1; state <= IDLE; end
                else begin qt <= qt - 1'b1; state <= PV; end
            default: state <= IDLE;
        endcase
        if (rst) begin state <= IDLE; lt <= 0; li <= 0; lh <= 0; done <= 0; end
    end
endmodule
