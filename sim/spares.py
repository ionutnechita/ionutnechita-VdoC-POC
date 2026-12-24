"""Module AI de rezerva la VdoC-4 Max (H17) -> results/v14_*    (python3 -m sim.spares)"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from . import cost, lifetime, v2
from . import continuous as co
from .cost5 import C5
from .run import OUT, num, write_csv, write_tex
from .run_v6 import EXTRA, MAX, P4Q, SET_W, at

ACTIVE, CHIPS, YEARS = 8, 2000, 10
MODES = ("active", "rece", "rotatie")
NAMES = {"active": "toate active", "rece": "rezervă rece", "rotatie": "rotație"}
DECODER_CM2, DISC_CM2 = 1.06, 38.5


def chip(m):
    return replace(MAX, name=f"Max {m}", tiles=m)


def state(a):
    """(debit, uzura, W, f) cu `k` module functionale din `m`."""
    m, mode, k, coolant, cap = a
    on = k if mode == "active" else min(k, ACTIVE)
    s, pr = chip(m), co.warm(at(cap), coolant)
    x = v2._sustained(s, pr, P4Q, v2.V2Params(), on)
    t, v, j, _ = co.wear(P4Q, x[1], x[3], v2.Chip(s, pr, P4Q).guard(x[3]))
    if mode == "rotatie":
        cond = [(t, v, j, on / k)] * k
    else:
        cond = [(t, v, j, 1.0)] * on + [(t, v, j, 0.0)] * (k - on)
    return x[0], cond, x[4], x[1]


def variant(a):
    """Un scenariu: (stari pe k, [(ramas %, cipuri >= 95 %, debit absolut) pe an])."""
    m, mode, coolant, cap, eta = a
    st = {k: state((m, mode, k, coolant, cap)) for k in range(1, m + 1)}
    # acelasi nume, deci aceleasi numere aleatoare ca in sim.continuous
    r = lifetime.run("Max", CHIPS, 15, eta, cap={0: 0.0, **{k: x[0] for k, x in st.items()}},
                     cond={k: x[1] for k, x in st.items()})
    return st[m], r


def price(m, c=cost.CostParams()):
    """Pretul cu toate modulele functionale la livrare."""
    return c.markup * cost.chip_cost(replace(c, extra_usd=sum(EXTRA.values())), m, 0, True)


def delivered(r, years=YEARS):
    """Debitul mediu livrat, cu regula trapezelor."""
    return sum((r[y][2] + r[y + 1][2]) / 2 for y in range(years)) / years


def area(m, c=cost.CostParams()):
    return m * c.ai_cm2 + c.cpu_cm2 + c.zk_cm2 + DECODER_CM2


def main():
    OUT.mkdir(exist_ok=True)
    cc, server = cost.CostParams(), C5().venice_server
    keys = [(8, "active", 30.0, w, e) for w in (SET_W, 650.0) for e in (15.0, 30.0)]
    keys += [(m, d, 30.0, SET_W, e) for m in (9, 10) for d in MODES for e in (15.0, 30.0)]
    keys += [(m, "active", 30.0, 650.0, 15.0) for m in (9, 10)]       # explorare
    keys += [(m, "active", 45.0, SET_W, 15.0) for m in (8, 10)]       # explorare
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(keys, pool.map(variant, keys)))
    rows, tex = [], []
    for k in keys:
        m, mode, coolant, cap, eta = k
        (rate, _, w, f), r = res[k]
        full = price(m) + server + cost.energy_usd(cc, w, YEARS)
        rows.append((m, mode, coolant, cap, eta, rate, f, w, r[5][0], r[10][0], r[10][1], r[10][2],
                     delivered(r), price(m), full / delivered(r), (full - server) / delivered(r),
                     100 * area(m) / DISC_CM2))
    by = dict(zip(keys, rows))
    write_csv("v14_rezerve.csv", ("module", "mod", "lichid_c", "putere_w", "eta", "debit_initial", "frecventa", "consum_w",
              "ramas_5_pct", "ramas_10_pct", "cipuri_95_pct", "debit_10_ani", "debit_livrat", "pret_usd",
              "usd_pe_debit", "usd_pe_debit_fara_server", "disc_pct"), rows)
    show = [(8, "active", 650.0), (8, "active", SET_W)] + [(m, d, SET_W) for m in (9, 10) for d in MODES]
    for m, d, w in show:
        a = by[m, d, 30.0, w, 15.0]
        tex.append((str(m), NAMES[d], num(w, 0), num(a[5], 2), num(a[11], 2), num(a[9]), num(a[14], 0)))
    write_tex("v14_rezerve.tex", tex)
    print((OUT / "v14_rezerve.csv").read_text())


if __name__ == "__main__":
    main()
