// Banc de test pentru decoder_compact: aceeasi intrare ca tb_decoder.cpp;
// iesirea = cicluri de la ultima masurare (negativ la depasirea unei liste), corectia pe muchii, contorul g al fiecarui varf.
#include "Vdecoder_compact.h"
#include "Vdecoder_compact___024root.h"
#include "verilated.h"
#include <iostream>
#include <string>

static int width(int n) { int w = 0; while ((1 << w) < n) w++; return w; }

int main() {
    std::ios::sync_with_stdio(false);
    const int H = (D_ + 1) / 2, S = D_ * D_ + N_, HW = width(H), IW = width(D_ - 1);
    Vdecoder_compact top;
    auto clk = [&] { top.clk = 0; top.eval(); top.clk = 1; top.eval(); };
    top.rst = 1; top.in_valid = 0; clk(); clk(); top.rst = 0; clk();
    std::string line;
    while (std::getline(std::cin, line)) {
        std::string fix(R_ * S, '0'), g(R_ * N_, '0');
        int n = 0;
        auto step = [&] {
            clk(); n++;
            if (!top.fix_valid) return;
            int a = top.fix_v, h = a & ((1 << HW) - 1), i = (a >> HW & ((1 << IW) - 1)) + 1, t = a >> (HW + IW);
            int j = 2 * h + i % 2, k = (i - 1) * H + h, q = top.fix_dir, e;
            if (q < 4) e = t * S + (q < 2 ? i - 1 : i) * D_ + j - 1 + q % 2;
            else e = (q == 4 ? t - 1 : t) * S + D_ * D_ + k;
            fix[e] = fix[e] == '0' ? '1' : 'X';          // o corectie repetata ar fi o eroare
        };
        for (int t = 0; t < R_; t++) {
            while (!top.ready) clk();
            for (int k = 0; k < N_; k++) {
                int b = line[t * N_ + k] == '1';
#if N_ > 64
                if (b) top.in_syn[k / 32] |= 1u << (k % 32); else top.in_syn[k / 32] &= ~(1u << (k % 32));
#else
                if (b) top.in_syn |= 1ull << k; else top.in_syn &= ~(1ull << k);
#endif
            }
            top.in_valid = 1; clk(); top.in_valid = 0;
        }
        while (!top.done && n < 200000) step();
        for (int v = 0; v < R_ * N_; v++) {
            int k = v % N_, a = SMALL_ ? v : ((v / N_) << IW | (k / H)) << HW | (k % H);
            g[v] = char('0' + (top.rootp->decoder_compact__DOT__mg0[a] & 3));
        }
        std::cout << (top.fail ? -n : n) << " " << fix << " " << g << "\n";
    }
}
