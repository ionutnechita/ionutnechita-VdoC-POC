"""Experimentele H8 (decodor cuantic) -> results/v5_*    (python3 -m sim.run_v5)"""
import math
import statistics as st
from concurrent.futures import ProcessPoolExecutor

from . import decoder as dec
from . import v2
from .layers import CYCLE_US, NVQ_US, VDOC_US
from .model import PROFILES
from .run import OUT, num, write_csv, write_tex

PS = (0.005, 0.01, 0.015, 0.02, 0.025, 0.03)
DS = (3, 5, 7, 9)
SHOTS = 40000
P_REF, D_REF = 0.005, 25
PJ_OP, UTIL, TILE_W, OP_NS = 20.0, 0.05, 75.0, 1.0
ASIC_MW, ASIC_MM2 = 8.0, 0.06             # Barber et al. 2025, d = 23


def tile_ops(pj=PJ_OP, util=UTIL):
    return TILE_W / (pj * 1e-12) * util


def need_ops(ops_window, d):
    """Operatii/s pentru un qubit logic: doua tipuri de eroare, d cicluri utile."""
    return 2 * ops_window / (d * CYCLE_US * 1e-6)


def quant(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(q * len(xs)) - 1)]


def main():
    OUT.mkdir(exist_ok=True)
    acc = [(d, d, p, SHOTS // 8, s) for p in PS for d in DS for s in range(8)]
    cost = [(d, 2 * d, p, n // 8, s) for d, p, n in
            [(d, P_REF, 2000) for d in (5, 9, 13, 17, 21)]
            + [(D_REF, P_REF, 10000), (D_REF, 0.001, 2000), (D_REF, 0.01, 2000)]
            for s in range(8)]
    jobs = sorted(acc + cost, key=lambda j: -j[0] ** 3 * j[2] * j[3])
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(jobs, pool.map(dec.run, jobs)))

    rate, rows = {}, []
    for p in PS:
        for d in DS:
            fails = sum(x[0] for s in range(8) for x in res[d, d, p, SHOTS // 8, s])
            rate[p, d] = dec.per_cycle(fails / SHOTS, d)
            rows.append((p, d, fails, rate[p, d]))
    write_csv("v5_acuratete.csv", ("p", "distanta", "erori", "eroare_pe_ciclu"), rows)
    write_csv("v5_acuratete_grafic.csv", ("p", *(f"d{d}" for d in DS)),
              [(100 * p, *(rate[p, d] for d in DS)) for p in PS])
    lam = [(p, (rate[p, DS[0]] / rate[p, DS[-1]]) ** (1 / (len(DS) - 1))) for p in PS
           if rate[p, DS[-1]] > 0]
    write_csv("v5_lambda.csv", ("p", "lambda"), lam)

    tiles = v2.sustained(v2.V3, PROFILES["datacenter"])[0]
    rows, tex = [], []
    for d, p in sorted({(j[0], j[2]) for j in cost}, key=lambda x: (x[1] != P_REF, x)):
        xs = [x for j in cost if (j[0], j[2]) == (d, p) for x in res[j]]
        mean, tail = st.fmean(x[1] for x in xs), quant([x[1] for x in xs], 0.999)
        q = tiles * tile_ops() / need_ops(mean, d)
        rows.append((d, p, len(xs), mean, tail, max(x[1] for x in xs),
                     mean * OP_NS / 1000, tail * OP_NS / 1000, d * CYCLE_US, q))
        tex.append((str(d), num(100 * p), num(mean / d, 0), num(mean * OP_NS / 1000),
                    num(tail * OP_NS / 1000), num(d * CYCLE_US), num(q, 0)))
    write_csv("v5_cost.csv", ("distanta", "p", "ferestre", "operatii_medie",
              "operatii_99_9", "operatii_max", "latenta_medie_us", "latenta_99_9_us",
              "limita_us", "qubiti_logici"), rows)
    write_tex("v5_cost.tex", tex)
    ref = next(r for r in rows if r[:2] == (D_REF, P_REF))
    need = need_ops(ref[3], D_REF)

    sens = [(n, tiles * tile_ops(pj, u) / need) for n, pj, u in (
        ("referință", PJ_OP, UTIL), ("utilizare 1\\%", PJ_OP, .01),
        ("utilizare 20\\%", PJ_OP, .2), ("5\\,pJ pe operație", 5., UTIL),
        ("50\\,pJ pe operație", 50., UTIL))]
    write_csv("v5_sens.csv", ("varianta", "qubiti_logici"), sens)
    # Pentru 880 de qubiti logici: module AI fata de decodoare dedicate
    n = 880
    used = n * need / tile_ops()
    write_csv("v5_comparatie.csv", ("solutie", "putere_w", "arie_mm2"), [
        ("module AI", used * 800 / tiles, used * 150),
        ("ASIC dedicat", 2 * n * ASIC_MW / 1000, 2 * n * ASIC_MM2)])
    write_tex("v5_sens.tex", [(a, num(b, 0)) for a, b in sens])
    d5 = next(r for r in rows if r[0] == 5)
    react = [2 * 5 * CYCLE_US + link + d5[6] for link in (NVQ_US, VDOC_US)]
    write_csv("v5_reactie.csv", ("decodare_d5_us", "nvqlink_us", "vdoc_us", "castig_pct"),
              [(d5[6], *react, 100 * (1 - react[1] / react[0]))])
    for f in ("acuratete", "lambda", "cost", "sens", "comparatie", "reactie"):
        print("==", f, "\n" + (OUT / f"v5_{f}.csv").read_text())


if __name__ == "__main__":
    main()
