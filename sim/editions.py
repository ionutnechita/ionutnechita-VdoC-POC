"""Eco, Max 8 si Max 10 pe urmele Azure (H18) -> results/v15_*    (python3 -m sim.editions)"""
from concurrent.futures import ProcessPoolExecutor

from . import cost, traces, v2
from .continuous import CONT
from .cost5 import C5
from .run import OUT, num, write_csv, write_tex
from .run_v3 import DT, SECONDS, STARTS, boot, j_per_work
from .run_v6 import ECO, MAX, P4, E, delay, watts
from .run_v6 import price as price_v6
from .spares import chip, price

FRESH = [s + 72 for s in STARTS]
LOADS = tuple(x / 10 for x in range(2, 19, 2))
LIMIT_MS = 100.0
FINE = (1.25, 1.3, 1.35)                           # explorare, dupa aflarea verdictului H18d
SHOW = (("E*", E), ("Eco", ECO), ("Max 8", MAX), ("Max 10", chip(10)))


def job(key):
    name, start, load, i = key
    return v2.simulate(SHOW[i][1], CONT, traces.demand(name, start, SECONDS, DT, load), DT, P4)


def usd(i):
    """Pretul, cu toate modulele functionale la livrare."""
    return price_v6(SHOW[i][1]) if i < 2 else price(SHOW[i][1].m)


def main():
    OUT.mkdir(exist_ok=True)
    c, server = cost.CostParams(), C5().venice_server
    cells = [("conv", x) for x in LOADS] + [("code", x) for x in (.4, .8)]
    keys = [(n, s, x, i) for n, x in cells for i in range(4) for s in FRESH]
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(keys, pool.map(job, keys, chunksize=4)))
        fine = [("conv", s, x, i) for x in FINE for i in (2, 3) for s in FRESH]
        res.update(zip(fine, pool.map(job, fine, chunksize=4)))
    rows = {}
    for n, x in cells:
        runs = [[res[n, s, x, i] for s in FRESH] for i in range(4)]
        for i, r in enumerate(runs):
            save = 100 * (1 - j_per_work(r) / j_per_work(runs[0]))
            lo, hi = boot(runs[0], r) if i else (0.0, 0.0)
            w = watts(r)
            total = usd(i) + cost.energy_usd(c, w)
            rows[n, x, i] = (n, 100 * x, SHOW[i][0], w, delay(r), sum(a["left"] for a in r), save, lo, hi,
                             100 * (j_per_work(r) / j_per_work(runs[2]) - 1), usd(i), total, total + server,
                             (total + server) / x, total / x, max(a["tmax_c"] for a in r))
    write_csv("v15_urme.csv", ("urma", "sarcina", "editie", "putere_w", "intarziere_ms", "rest", "economie_vs_Estea_pct",
              "ic_jos", "ic_sus", "energie_vs_max8_pct", "pret_usd", "cost_5_ani", "cu_server", "cu_server_pe_sarcina",
              "pe_sarcina", "tmax_c"), rows.values())
    out = []
    for x in FINE:
        for i in (2, 3):
            r = [res["conv", s, x, i] for s in FRESH]
            total = usd(i) + server + cost.energy_usd(c, watts(r))
            out.append((100 * x, SHOW[i][0], watts(r), delay(r), total, total / x))
    write_csv("v15_fin.csv", ("sarcina", "editie", "putere_w", "intarziere_ms", "cu_server", "cu_server_pe_sarcina"), out)
    tops, rule = [], []
    for i in range(4):
        ok = [x for x in LOADS if rows["conv", x, i][4] <= LIMIT_MS]
        x = max(ok)
        tops.append((SHOW[i][0], 100 * x, *(rows["conv", x, i][k] for k in (4, 3, 12, 13, 14))))
    write_csv("v15_maxim.csv", ("editie", "sarcina_maxima", "intarziere_ms", "putere_w", "cu_server",
              "cu_server_pe_sarcina", "pe_sarcina"), tops)
    for x in LOADS:
        ok = [rows["conv", x, i] for i in range(4) if rows["conv", x, i][4] <= LIMIT_MS]
        rule.append((100 * x, *(rows["conv", x, i][11] for i in range(4)), *(rows["conv", x, i][4] for i in range(4)),
                     min(ok, key=lambda r: r[11])[2] if ok else "niciuna"))
    write_csv("v15_regula.csv", ("sarcina", "e", "eco", "max8", "max10", "ms_e", "ms_eco", "ms_max8", "ms_max10", "alegere"), rule)
    write_tex("v15_regula.tex", [
        (num(r[0], 0), *(f"{num(r[2 + k], 0)}" if r[6 + k] <= LIMIT_MS else "--" for k in range(3)),
         *(num(r[6 + k], 0) for k in range(3))) for r in rule])
    for f in ("maxim", "fin"):
        print("==", f, "\n" + (OUT / f"v15_{f}.csv").read_text())


if __name__ == "__main__":
    main()
