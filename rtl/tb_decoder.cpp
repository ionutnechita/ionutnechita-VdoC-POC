// Banc de test pentru decoder_core: o linie de intrare = sindromul ferestrei (R*N caractere 0/1);
// o linie de iesire = cicluri de la ultima masurare, corectia, muchiile pline.
#include "Vdecoder_core.h"
#include "verilated.h"
#include <iostream>
#include <string>
#include <type_traits>

template <class T> static int bit(const T& x, int i) {
    if constexpr (std::is_integral_v<T>) return (x >> i) & 1;
    else return (x[i / 32] >> (i % 32)) & 1;
}

int main() {
    std::ios::sync_with_stdio(false);
    Vdecoder_core top;
    auto clk = [&] { top.clk = 0; top.eval(); top.clk = 1; top.eval(); };
    top.rst = 1; top.in_valid = 0; top.in_syn = 0; clk(); clk(); top.rst = 0;
    std::string line, out;
    while (std::getline(std::cin, line)) {
        for (int t = 0; t < R_; t++) {
            unsigned s = 0;
            for (int k = 0; k < N_; k++) s |= unsigned(line[t * N_ + k] == '1') << k;
            top.in_syn = s; top.in_valid = 1; clk();
        }
        top.in_valid = 0;
        int n = 0;
        while (!top.done && n < 100000) { clk(); n++; }
        out = std::to_string(n) + " ";
        for (int i = 0; i < R_ * S_; i++) out += char('0' + bit(top.fix, i));
        out += " ";
        for (int i = 0; i < R_ * S_; i++) out += char('0' + bit(top.full, i));
        std::cout << out << "\n";
    }
}
