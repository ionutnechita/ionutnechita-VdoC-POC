"""Decodorul compact cu memorie mica (H21) -> results/v18_*    (python3 -m sim.rtl_memory)

Aceleasi unelte ca sim.rtl_compact. Aria este o estimare din densitati publicate sau presupuse.
"""
import random
import re
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from . import decoder as D
from . import rtl_compact as C
from . import rtl_decoder as X
from .rtl import RTL, have, sh
from .run import OUT, write_csv

LISTS = {3: dict(LQ=5, LE=5, LS=6), 5: dict(LQ=7, LE=6, LS=7), 9: dict(LQ=8, LE=7, LS=8), 25: dict(LQ=10, LE=9, LS=10)}
ENGINES = 2 * 880                                  # doua tipuri de eroare pe qubit logic
SRAM_BITS_MM2 = 32 * 2 ** 20                       # 5 nm, cu circuitele auxiliare; WikiChip
LOGIC_T_MM2 = 85e6                                 # ipoteza: jumatate din densitatea maxima la 5 nm
PAPER_MM2 = 106


def build(tmp, d, lists=None):
    return X.build(tmp, d, 2 * d, "decoder_compact", "decoder_compact.v", "tb_compact.cpp", lists or LISTS[d])


def bits(d):
    a = sum((n - 1).bit_length() for n in (2 * d, d - 1, (d + 1) // 2))
    k = LISTS[d]
    return d * (d * d - 1) * (a + 2 + 2 * 3 + 1) + (2 * a + 5 << k["LQ"]) + (2 * a + 7 << k["LE"]) + (2 * a << k["LS"])


def count(job):
    """Doar ciclurile; negative la depasire."""
    exe, d, p, n, seed = job
    g, rng = D.Graph(d, 2 * d), random.Random(f"mem-{d}-{p}-{seed}")
    text = []
    for _ in range(n):
        row = ["0"] * g.border
        for v in D.syndrome(g, D.sample(g, p, rng)):
            row[v] = "1"
        text.append("".join(row) + "\n")
    r = subprocess.run([str(exe)], input="".join(text), capture_output=True, text=True, check=True)
    out = [line.split(" ", 2)[:2] for line in r.stdout.splitlines()]
    assert len(out) == n and all("1" not in fix for c, fix in out if c[0] == "-")   # fara corectii la esec
    return [int(c) for c, _ in out]


def flags(d):
    return " ".join(f"-set {k} {v}" for k, v in dict(D=d, R=2 * d, SMALL=1, **LISTS[d]).items())


def transistors(tmp, d):
    """Logica fara memorii, in porti CMOS simple."""
    out = sh("yosys", "-p", f"read_verilog -sv {RTL / 'decoder_compact.v'}; chparam {flags(d)} decoder_compact; "
             "synth -flatten -top decoder_compact -run begin:fine; opt -full; techmap; opt; dfflegalize -cell $_DFF_P_ x; "
             "opt; abc -g cmos; opt_clean; stat -tech cmos")
    return int(re.findall(r"Estimated number of transistors:\s+(\d+)", out)[-1])


def place(tmp, d):
    js = Path(tmp) / f"small_{d}.json"
    sh("yosys", "-q", "-p", f"read_verilog -sv {RTL / 'decoder_compact.v'}; chparam {flags(d)} decoder_compact; "
       f"synth_ecp5 -top decoder_compact -json {js}")
    with ThreadPoolExecutor(3) as th:
        return list(th.map(lambda s: X.place(js, s), (1, 2, 3)))


def main():
    if not have(*X.TOOLS):
        raise SystemExit("lipsesc uneltele: " + ", ".join(t for t in X.TOOLS if not have(t)))
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(4) as pool, ThreadPoolExecutor(3) as th:
        pnr, tr = th.submit(place, tmp, 9), th.submit(transistors, tmp, 25)
        exe = dict(zip((3, 5, 25), th.map(lambda d: build(tmp, d), (3, 5, 25))))
        pnr, tr = pnr.result(), tr.result()
        exact = [(d, 4 * n, *X.merge(pool.map(X.compare, [(exe[d], d, 2 * d, ("random", p, n, 20 + s))
                                                         for s in range(4)]))[:5]) for d, p, n in ((3, .02, 10000), (5, .005, 10000), (25, .005, 250))]
        over = []
        for p, n in ((.005, 5000), (.007, 500), (.01, 100)):
            c = [x for part in pool.map(count, [(exe[25], 25, p, n, s) for s in range(4)]) for x in part]
            ok = sorted(x for x in c if x > 0)
            over.append((p, len(c), len(c) - len(ok), sum(ok) / len(ok) if ok else "", X.quant(ok, .999) if ok else "",
                         ok[-1] if ok else ""))
    write_csv("v18_corect.csv", ("d", "ferestre", "sindrom_ramas", "grupuri_diferite", "erori_verilog", "erori_python",
                                 "decizii_diferite"), exact)
    write_csv("v18_depasiri.csv", ("p", "ferestre", "depasiri", "cicluri_mediu", "cicluri_999", "cicluri_max"), over)
    b = bits(25)
    mem, logic = ENGINES * b / SRAM_BITS_MM2, ENGINES * tr / LOGIC_T_MM2
    write_csv("v18_arie.csv", ("biti_pe_motor", "biti_inainte", "tranzistori_pe_motor", "memorie_mm2", "logica_mm2", "total_mm2",
                               "articol_mm2"), [(b, C.bits(25), tr, mem, logic, mem + logic, PAPER_MM2)])
    write_csv("v18_fpga.csv", ("lut", "fmax_mhz"), pnr)
    for f in ("corect", "depasiri", "arie", "fpga"):
        print("==", f, "\n" + (OUT / f"v18_{f}.csv").read_text())


if __name__ == "__main__":
    main()
