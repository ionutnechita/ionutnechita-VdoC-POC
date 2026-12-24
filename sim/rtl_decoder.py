"""Decodorul Union-Find in Verilog (H19) -> results/v16_*    (python3 -m sim.rtl_decoder)

Cere Verilator, un compilator C++, Yosys si nextpnr-ecp5 in PATH. Circuitul este simulat,
apoi sintetizat, plasat si rutat; nu este o masuratoare pe placa.
"""
import itertools
import json
import random
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from . import decoder as D
from .rtl import RTL, have, sh
from .run import OUT, num, write_csv, write_tex

TOOLS = ("verilator", "g++", "make", "yosys", "nextpnr-ecp5")
CYCLE_US = 1.1                                     # durata unui ciclu cuantic
LUTS = 24288                                       # ECP5-25F


def build(tmp, d, r, core="decoder_core", src="decoder.v", bench="tb_decoder.cpp", small=None):
    n = (d * d - 1) // 2
    out = Path(tmp) / f"{core}_{d}_{r}"
    extra = ["-GSMALL=1", *(f"-G{k}={x}" for k, x in small.items())] if small else []
    sh("verilator", "--cc", "--exe", "--build", "-j", "2", "-O3", "-Wno-fatal", "-Wno-lint", "--top-module", core,
       f"-GD={d}", f"-GR={r}", *extra, "-CFLAGS", f"-O2 -std=c++17 -DR_={r} -DN_={n} -DS_={d * d + n} -DD_={d} -DSMALL_={int(bool(small))}",
       "--Mdir", out, RTL / src, RTL / bench)
    return out / f"V{core}"


def drive(exe, g, hots):
    """[(cicluri, corectia, muchiile pline)] pentru fiecare sindrom."""
    text = "".join("".join("1" if v in h else "0" for v in range(g.border)) + "\n" for h in hots)
    r = subprocess.run([str(exe)], input=text, capture_output=True, text=True, check=True)
    m, rows = len(g.ends), []             # aceeasi ordine a muchiilor ca in Python
    for line in r.stdout.splitlines():
        n, fix, full = line.split()
        if len(full) == g.border:                  # varianta compacta da contorul fiecarui varf
            c = [int(x) for x in full] + [0] * m
            full = "".join("1" if c[a] + (c[b] if b < g.border else 0) >= 2 else "0" for a, b in g.ends)
        assert "1" not in fix[m:] + full[m:]
        rows.append((int(n), {e for e in range(m) if fix[e] == "1"}, {e for e in range(m) if full[e] == "1"}))
    assert len(rows) == len(hots)
    return rows


def top(g, edges):
    return sum(g.top[e] for e in edges) % 2


def compare(job):
    """Contoare pe aceleasi erori: sindrom ramas, muchii diferite de Python, erori logice; si ciclurile."""
    exe, d, r, errors = job
    g = D.Graph(d, r)
    if errors[0] == "random":
        _, p, shots, seed = errors
        rng = random.Random(f"rtl-{d}-{r}-{p}-{seed}")
        errors = [D.sample(g, p, rng) for _ in range(shots)]
    hots = [D.syndrome(g, e) for e in errors]
    left = grown = hw = py = split = 0
    cycles = []
    for e, h, (n, fix, full) in zip(errors, hots, drive(exe, g, hots)):
        ref = []
        pyfix, *_ = D.decode(g, h, ref)
        left += D.syndrome(g, fix) != h
        grown += full != set(ref)
        a, b = top(g, e) ^ top(g, fix), top(g, e) ^ top(g, pyfix)
        hw, py, split = hw + a, py + b, split + (a != b)
        cycles.append(n)
    return left, grown, hw, py, split, cycles


def merge(parts):
    parts = list(parts)
    return [sum(p[i] for p in parts) for i in range(5)] + [sorted(c for p in parts for c in p[5])]


def chunks(xs, n):
    return [xs[i::n] for i in range(n)]


def quant(c, q):
    return c[min(len(c) - 1, int(q * len(c)))]


def synth(tmp, d, r):
    js = Path(tmp) / f"dec_{d}.json"
    sh("yosys", "-p", f"read_verilog -sv {RTL / 'decoder.v'}; chparam -set D {d} -set R {r} decoder; "
             f"synth_ecp5 -top decoder -json {js}; tee -o {js}.stat stat -json")
    cells = json.loads(Path(f"{js}.stat").read_text())["design"]["num_cells_by_type"]
    lut = cells.get("LUT4", 0) + 2 * cells.get("CCU2C", 0)
    return js, lut, cells.get("TRELLIS_FF", 0)


def place(js, seed, size="25k"):
    rep = Path(f"{js}.{seed}.rep")
    sh("nextpnr-ecp5", f"--{size}", "--package", "CABGA381", "--json", js, "--freq", "100", "--seed", seed,
       "--lpf-allow-unconstrained", "--report", rep, "--timing-allow-fail", "--quiet")
    r = json.loads(rep.read_text())
    return r["utilization"]["TRELLIS_COMB"]["used"], min(f["achieved"] for f in r["fmax"].values())


def correctness(pool, exe):
    """Verificarile fara abatere: toate sindroamele la d=3, erori simple si perechi, ferestre aleatoare."""
    g3, g33, g5 = D.Graph(3, 6), D.Graph(3, 3), D.Graph(5, 10)
    all_syn = [{v for v in range(12) if s >> v & 1} for s in range(4096)]
    bad = sum(D.syndrome(g33, fix) != h for h, (_, fix, _) in zip(all_syn, drive(exe[3, 3], g33, all_syn)))
    pairs = [list(c) for c in itertools.combinations(range(len(g5.ends)), 2)]
    rows = [("toate sindroamele, d=3, 3 cicluri", 4096, bad, "", "")]
    for name, d, r, errs in (("erori simple, d=3", 3, 6, [[e] for e in range(len(g3.ends))]),
                             ("perechi de erori, d=5", 5, 10, pairs)):
        m = merge(pool.map(compare, [(exe[d, r], d, r, c) for c in chunks(errs, 4) if c]))
        rows.append((name, len(errs), m[0], m[1], m[2]))
    return rows


def main():
    if not have(*TOOLS):
        raise SystemExit("lipsesc uneltele: " + ", ".join(t for t in TOOLS if not have(t)))
    OUT.mkdir(exist_ok=True)
    sizes = ((3, 3), (3, 6), (5, 10), (7, 14))
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(4) as pool, ThreadPoolExecutor(6) as th:
        nets = {d: th.submit(synth, tmp, d, 2 * d) for d in (3, 5, 7)}
        exe = dict(zip(sizes, th.map(lambda x: build(tmp, *x), sizes)))
        exact = correctness(pool, exe)
        shots = {(5, .01): 50000, (5, .005): 25000, (3, .005): 25000, (3, .01): 25000, (7, .005): 5000, (7, .01): 5000}
        res = {(d, p): merge(pool.map(compare, [(exe[d, 2 * d], d, 2 * d, ("random", p, n, s)) for s in range(4)]))
               for (d, p), n in shots.items()}
        nets = {d: f.result() for d, f in nets.items()}
        pnr = list(th.map(lambda s: (s, *place(nets[5][0], s)), (1, 2, 3)))

    mhz = min(x[2] for x in pnr)
    write_csv("v16_corect.csv", ("test", "cazuri", "sindrom_ramas", "grupuri_diferite", "erori_logice"), exact)
    write_csv("v16_ferestre.csv", ("d", "p", "ferestre", "sindrom_ramas", "grupuri_diferite", "erori_verilog",
              "erori_python", "decizii_diferite", "cicluri_mediu", "cicluri_999", "cicluri_max", "us_mediu", "us_999", "limita_us"),
              [(d, p, 4 * n, *res[d, p][:5], sum(c := res[d, p][5]) / len(c), quant(c, .999), c[-1],
                sum(c) / len(c) / mhz, quant(c, .999) / mhz, d * CYCLE_US) for (d, p), n in shots.items()])
    write_csv("v16_arie.csv", ("d", "unitati", "lut", "bistabile", "lut_pe_unitate"),
              [(d, u := d * (d * d - 1), lut, ff, lut / u) for d, (_, lut, ff) in nets.items()])
    write_csv("v16_fpga.csv", ("samanta", "lut", "fmax_mhz"), pnr)
    write_tex("v16_decodor.tex", [
        (str(d), str(d * (d * d - 1)), num(nets[d][1], 0), num(sum(c := res[d, .005][5]) / len(c), 0), num(quant(c, .999), 0),
         num(quant(c, .999) / mhz, 2), num(d * CYCLE_US)) for d in (3, 5, 7)])
    for f in ("corect", "ferestre", "arie", "fpga"):
        print("==", f, "\n" + (OUT / f"v16_{f}.csv").read_text())


if __name__ == "__main__":
    main()
