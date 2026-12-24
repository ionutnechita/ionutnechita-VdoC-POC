"""Decodorul compact in Verilog (H20) -> results/v17_*    (python3 -m sim.rtl_compact)

Aceleasi unelte si aceeasi verificare ca sim.rtl_decoder. La d = 25 circuitul este doar simulat
si sintetizat; ceasul de 1 GHz este o ipoteza pentru un ASIC.
"""
import itertools
import json
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from . import decoder as D
from . import rtl_decoder as X
from .rtl import RTL, have, sh
from .run import OUT, num, write_csv, write_tex

ASIC_MHZ = 1000
SHOTS = {(5, .005): 25000, (5, .01): 25000, (7, .005): 10000, (9, .005): 5000, (25, .005): 1000}   # pe lucrator


def build(tmp, d, r):
    return X.build(tmp, d, r, "decoder_compact", "decoder_compact.v", "tb_compact.cpp")


def bits(d):
    """Bitii de memorie, cu adancimi puteri ale lui 2, ca in circuit."""
    a = sum((n - 1).bit_length() for n in (2 * d, d - 1, (d + 1) // 2))
    return (1 << a) * ((a + 7) + 2 * 3 + (a + 5) + (a + 7) + 2 * a + 1)


def synth(tmp, d):
    js = Path(tmp) / f"compact_{d}.json"
    sh("yosys", "-p", f"read_verilog -sv {RTL / 'decoder_compact.v'}; chparam -set D {d} -set R {2 * d} decoder_compact; "
       f"synth_ecp5 -top decoder_compact -json {js}; tee -o {js}.stat stat -json")
    c = json.loads(Path(f"{js}.stat").read_text())["design"]["num_cells_by_type"]
    return js, c.get("LUT4", 0) + 2 * c.get("CCU2C", 0) + 4 * c.get("TRELLIS_DPR16X4", 0), c.get("DP16KD", 0)


def main():
    if not have(*X.TOOLS):
        raise SystemExit("lipsesc uneltele: " + ", ".join(t for t in X.TOOLS if not have(t)))
    OUT.mkdir(exist_ok=True)
    sizes = ((3, 3), (3, 6), (5, 10), (7, 14), (9, 18), (25, 50))
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(4) as pool, ThreadPoolExecutor(4) as th:
        exe = dict(zip(sizes, th.map(lambda x: build(tmp, *x), sizes)))
        nets = dict(zip((5, 7, 9, 25), th.map(lambda d: synth(tmp, d), (5, 7, 9, 25))))
        pnr = {d: list(th.map(lambda s: X.place(nets[d][0], s), (1, 2, 3))) for d in (5, 7, 9)}
        g33 = D.Graph(3, 3)
        hots = [{v for v in range(12) if s >> v & 1} for s in range(4096)]
        bad = sum(D.syndrome(g33, f) != h for h, (_, f, _) in zip(hots, X.drive(exe[3, 3], g33, hots)))
        exact = [("toate sindroamele, d=3, 3 cicluri", 4096, bad, "", "")]
        pairs = [list(c) for c in itertools.combinations(range(len(D.Graph(5, 10).ends)), 2)]
        for name, d, errs in (("erori simple, d=3", 3, [[e] for e in range(len(D.Graph(3, 6).ends))]),
                              ("perechi de erori, d=5", 5, pairs)):
            m = X.merge(pool.map(X.compare, [(exe[d, 2 * d], d, 2 * d, c) for c in X.chunks(errs, 4)]))
            exact.append((name, len(errs), *m[:3]))
        res = {(d, p): X.merge(pool.map(X.compare, [(exe[d, 2 * d], d, 2 * d, ("random", p, n, 10 + s)) for s in range(4)]))
               for (d, p), n in SHOTS.items()}

    mhz = {d: min(f for _, f in v) for d, v in pnr.items()} | {25: ASIC_MHZ}
    write_csv("v17_corect.csv", ("test", "cazuri", "sindrom_ramas", "grupuri_diferite", "erori_logice"), exact)
    rows = []
    for (d, p), n in SHOTS.items():
        *m, c = res[d, p]
        q, lim = X.quant(c, .999), d * X.CYCLE_US
        rows.append((d, p, 4 * n, *m, sum(c) / len(c), q, c[-1], mhz[d], q / mhz[d], lim, q / lim))
    write_csv("v17_ferestre.csv", ("d", "p", "ferestre", "sindrom_ramas", "grupuri_diferite", "erori_verilog", "erori_python",
              "decizii_diferite", "cicluri_mediu", "cicluri_999", "cicluri_max", "mhz", "us_999", "limita_us", "mhz_necesari"), rows)
    write_csv("v17_arie.csv", ("d", "lut_sinteza", "lut_plasat", "blocuri_ram", "biti_memorie", "mhz_min", "mhz_max"),
              [(d, nets[d][1], pnr[d][0][0] if d in pnr else "", nets[d][2], bits(d), mhz[d],
                max(f for _, f in pnr[d]) if d in pnr else "") for d in nets])
    write_tex("v17_compact.tex", [
        (str(r[0]), num(pnr[r[0]][0][0], 0) if r[0] in pnr else "--", num(bits(r[0]) / 1000, 0), num(r[9], 0), num(r[11], 0),
         num(r[12]), num(r[13])) for r in rows if r[1] == .005])
    for f in ("corect", "ferestre", "arie"):
        print("==", f, "\n" + (OUT / f"v17_{f}.csv").read_text())


if __name__ == "__main__":
    main()
