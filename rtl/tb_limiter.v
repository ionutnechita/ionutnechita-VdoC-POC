// Banc de test in bucla inchisa: consumul real = total * gain / 1024.
// Intrare (un rand pe pas): rst want_ai want_cpu exempt valid gain noise delay
// Iesire: total give_ai give_cpu consum_real cicluri
`timescale 1ns/1ps
module tb;
    reg clk = 0, rst = 1, tick = 0, valid = 1;
    reg [15:0] seen = 0, exempt = 0, want_ai = 0, want_cpu = 0;
    wire [15:0] give_ai, give_cpu, total;
    wire done, failsafe;
    limiter dut (.clk(clk), .rst(rst), .tick(tick), .seen_valid(valid), .seen(seen), .exempt(exempt),
                 .want_ai(want_ai), .want_cpu(want_cpu), .give_ai(give_ai), .give_cpu(give_cpu),
                 .total(total), .done(done), .failsafe(failsafe));
    always #5 clk = ~clk;

    integer fi, fo, n, r, a, c, e, v, g, z, d, i, cyc, s;
    integer hist [0:31];
    reg [1023:0] name;
    initial begin
        if (!$value$plusargs("in=%s", name)) $finish;
        fi = $fopen(name, "r");
        if (!$value$plusargs("out=%s", name)) $finish;
        fo = $fopen(name, "w");
        n = $fscanf(fi, "%d %d %d %d %d %d %d %d", r, a, c, e, v, g, z, d);
        while (n == 8) begin
            if (r != 0) begin
                @(negedge clk) rst = 1;
                @(negedge clk) rst = 0;
                for (i = 0; i < 32; i = i + 1) hist[i] = 2400;
            end
            s = hist[d] + z;
            seen = (s < 0) ? 0 : (s > 65535) ? 65535 : s;
            want_ai = a;  want_cpu = c;  exempt = e;  valid = (v != 0);
            @(negedge clk) tick = 1;
            @(negedge clk) tick = 0;
            cyc = 1;
            while (!done) begin @(negedge clk); cyc = cyc + 1; end
            for (i = 31; i > 0; i = i - 1) hist[i] = hist[i - 1];
            hist[0] = (total * g) / 1024;
            $fdisplay(fo, "%0d %0d %0d %0d %0d", total, give_ai, give_cpu, hist[0], cyc);
            n = $fscanf(fi, "%d %d %d %d %d %d %d %d", r, a, c, e, v, g, z, d);
        end
        $fclose(fo);
        $finish;
    end
endmodule
