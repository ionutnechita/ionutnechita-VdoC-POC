"""VdoC-4, experimentele H9 -> results/v6_*

    python3 -m sim.run_v6            # toate, circa 1,5 minute
    python3 -m sim.run_v6 static     # doar H9c, bugetul si longevitatea

E* = E cu stratul 3 oprit cand nu exista QPU, la fel ca VdoC-4.
"""
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product

from . import cost, lifetime, traces, transient, v2
from .model import PROFILES, Params, make_workload
from .run import OUT, ci95, num, write_csv, write_tex
from .run_v2 import WORST
from .run_v3 import DT, SECONDS, STARTS, boot, j_per_work

SEEDS = range(200, 205)
NEW = [s + 145 for s in STARTS]              # la mijloc intre ferestrele vechi
IDLE_W, QPU_W, MOL_W = 1.0, 19.0, 1.0        # strat 3 oprit / 880 qubiti; strat 2
OLD = Params()                               # E initial si VdoC-3: 10 W si 5 W
P4 = replace(OLD, quantum_w=IDLE_W, mol_w=MOL_W)
P4Q = replace(P4, quantum_w=QPU_W)
E, MAX = v2.Strategy(), replace(v2.V3, name="VdoC-4 Max")
EXTRA = {"mem3d": 200.0, "cim": 100.0, "adapt": 100.0}      # $, ipoteza
DC = PROFILES["datacenter"]
CAP, SET_W = transient.CAP_W, 740.0                              # punctul de lucru al limitatorului
LOADS = (0.2, 0.4, 0.6, 0.8, 1.0)


def edition(tiles, flags, name=None):
    on = {f: f in flags for f in EXTRA}
    return replace(v2.V3, name=name or f"{tiles}+{'+'.join(flags) or 'nimic'}",
                   tiles=tiles, **on)


def job(key):
    kind, x, load, s, p, q = key
    tr = (make_workload(kind, SECONDS, DT, x) if kind in ("ai", "zk", "mixt", "suprasarcina")
          else traces.demand(kind, x, SECONDS, DT, load))
    return v2.simulate(s, DC, tr, DT, p, q)


def life(a):
    name, s, eta, demand = a
    return lifetime.run(name, 400, 15, eta, config=(s, True, demand), p=P4Q)


def price(s, c=cost.CostParams()):
    """Pretul unui cip; un modul AI de rezerva daca sunt mai mult de 4."""
    extra = sum(x for f, x in EXTRA.items() if getattr(s, f)) if s.pool else 0.0
    parts = cost.chip_cost(replace(c, extra_usd=extra), s.m, int(s.m > 4), True)
    return c.markup * parts


def watts(rs):
    return sum(r["energy_j"] for r in rs) / sum(r["seconds"] for r in rs)


def delay(rs):
    return sum(r["delay_ms"] * r["work"] for r in rs) / sum(r["work"] for r in rs)


def at(cap_w):
    return replace(DC, nominal_w=cap_w, boost_w=cap_w, cap_w=cap_w)


def breakdown(s, p, x):
    """Puterea pe straturi in regim stabil; x = rezultatul lui v2.sustained."""
    c = v2.Chip(s, DC, p)
    k = round(x[0] / x[1])
    f = [x[1]] * k + [c.fmin] * (c.m - k) + [max(c.fmin, .3)] * 2
    busy = [1.0] * k + [0.0] * (c.m - k) + [.3 / f[-1]] * 2
    temp, flow = [60.0] * c.n, [c.flow0] * c.n
    for _ in range(60):
        total, zp = c.total(f, busy, temp, [c.guard(t) for t in temp], c.overhead(flow))
        if s.adapt:
            flow = [(a + b) / 2 for a, b in zip(flow, c.new_flow(zp))]
        temp = [(t + c.coolant + w / (p.g_base + p.g_flow * y ** .8)) / 2
                for t, w, y in zip(temp, zp, flow)]
    q, t = c.q, sum(a * b for a, b in zip(busy, f)) / v2.BASE_ZONES
    near = 1 - q.near_hit + q.near_hit * q.near_cost if s.mem3d else 1
    # consumul static din v2.total: 30 W memorie, 15 W retea, 10 W baza; se
    # opreste doar memoria si reteaua, proportional
    off = 1 - q.uncore_eff * max(0.0, 1 - t) if s.uncore else 1
    out = [("8", p.pump_max_w * (sum(flow) / v2.BASE_ZONES) ** 3
            + (p.valve_w if s.adapt else 0)),
           ("7", sum(zp[:c.cpu + 1])),
           ("6", 30 * off + 70 * near * t + (q.near_static_w if s.mem3d else 0)
            + (q.cim_static_w if s.cim else 0)),
           ("5", 15 * off + 40 * t), ("4", sum(zp[z] for z in c.zk)), ("3", p.quantum_w),
           ("2", p.mol_w if s.adapt else 0.0), ("1", 10 + 25 * t)]
    out.append(("pierderi", p.loss * sum(w for _, w in out)))
    assert abs(sum(w for _, w in out) - total) < 1e-6
    return out, total


ECO = edition(4, (), "VdoC-4 Eco")            # verificat in main(): castigatorul explorarii
LAYERS = {"8": "8. Termo-mecanic", "7": "7. Calcul (CPU și AI)", "6": "6. Memorie",
          "5": "5. Interconectare", "4": "4. Încredere și control",
          "3": "3. Interfață cuantică", "2": "2. Molecular", "1": "1. Bază, I/O",
          "pierderi": "Pierderi de conversie"}


def static():
    """H9c, bugetul pe straturi si longevitatea."""
    OUT.mkdir(exist_ok=True)
    q0, rows, tex = v2.V2Params(), [], []
    for name, s, p, q in (("E", E, OLD, q0), ("VdoC-3", v2.V3, OLD, q0),
                          ("VdoC-4 Eco", ECO, P4Q, q0), ("VdoC-4 Max", MAX, P4Q, q0),
                          ("VdoC-4 Max, fara decodor", MAX, P4, q0),
                          ("pesimist", MAX, P4Q, WORST)):
        x, y = (v2.sustained(s, at(w), p, q) for w in (CAP, SET_W))
        rows.append((name, x[0], x[3], x[4], y[0], y[3], y[4]))
    for r in rows:
        if "fara" not in r[0]:
            tex.append((r[0], num(r[1], 2), num(r[4], 2), num(r[4] / rows[0][4], 2),
                        num(r[5], 0), num(r[6], 0)))
    write_csv("v6_debit.csv", ("configuratie", "debit_800", "tmax_800", "putere_800",
              "debit_740", "tmax_740", "putere_740"), rows)
    write_tex("v6_debit.tex", tex)
    # explorare adaugata la recitire: debitul daca puterea continua este limitata sub plafon
    cfg = ((E, OLD), (v2.V3, OLD), (MAX, P4Q))
    write_csv("v6_continuu.csv", ("putere_w", "e", "vdoc3", "max", "raport_vdoc3", "raport_max"), [
        (w, *d, d[1] / d[0], d[2] / d[0]) for w in (DC.nominal_w, DC.boost_w, SET_W, CAP)
        for d in [[v2.sustained(s, at(w), p, q0)[0] for s, p in cfg]]])
    rows = []
    for ex in (0.0, QPU_W * (1 + OLD.loss)):
        rs = [transient.run("reactiv+rampa", i, exempt_w=ex) for i in range(20)]
        rows.append((ex, max(r["peak_inst"] for r in rs), max(r["peak_win"] for r in rs),
                     sum(r["bad"] for r in rs), st.mean(r["lost_pct"] for r in rs)))
    write_csv("v6_limitator.csv", ("protejat_w", "varf_instant_w", "varf_10us_w",
              "ferestre_peste_800", "putere_pierduta_pct"), rows)
    (old, a), (new, b) = (breakdown(s, p, v2.sustained(s, at(SET_W), p))
                          for s, p in ((v2.V3, OLD), (MAX, P4Q)))
    write_csv("v6_buget.csv", ("strat", "vdoc3_w", "vdoc4_w"),
              [(k, x, y) for (k, x), (_, y) in zip(old, new)] + [("total", a, b)])
    write_tex("v6_buget.tex", [(LAYERS[k], num(x), num(y)) for (k, x), (_, y) in zip(old, new)]
              + [("Rezerva limitatorului", num(CAP - a), num(CAP - b))])
    jobs = [(n, s, eta, d) for n, s, d in (("VdoC-4 Eco", ECO, 2.0), ("VdoC-4 Max", MAX, 4.0))
            for eta in (15., 30.)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        lf = list(zip(jobs, pool.map(life, jobs)))
    write_csv("v6_viata.csv", ("configuratie", "eta", "an", "debit_pct", "cipuri_95_pct"),
              [(k[0], k[2], y, *r[y][:2]) for k, r in lf for y in (0, 5, 10, 15)])
    for f in ("debit", "limitator", "buget", "viata"):
        print("==", f, "\n" + (OUT / f"v6_{f}.csv").read_text())


def main():
    OUT.mkdir(exist_ok=True)
    c, q0 = cost.CostParams(), v2.V2Params()
    flags = [tuple(f for f, on in zip(EXTRA, x) if on) for x in product((0, 1), repeat=3)]
    options = [edition(m, f) for m in (4, 5, 6, 8) for f in flags]
    base = [("conv", x, .4, s, P4, q0) for s in options + [E] for x in STARTS]
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(base, pool.map(job, base, chunksize=4)))

        def total5(s, w):
            return price(s) + cost.energy_usd(c, w)

        scan = []
        for s in options + [E]:
            rs = [res["conv", x, .4, s, P4, q0] for x in STARTS]
            scan.append((total5(s, watts(rs)), s, price(s), watts(rs), delay(rs)))
        best = min(scan[:-1], key=lambda r: r[0])[1]
        eco = replace(best, name="VdoC-4 Eco")
        write_csv("v6_editii.csv", ("editie", "cost_5_ani_usd", "pret_usd", "putere_w",
                  "intarziere_ms"), [(r[1].name, r[0], *r[2:]) for r in scan])

        keys = [(w, i, 0, s, p, q0) for w in ("ai", "zk", "mixt", "suprasarcina")
                for i in SEEDS for s, p in ((E, OLD), (E, P4), (v2.V3, OLD), (eco, P4), (MAX, P4))]
        keys += [(w, i, 0, s, P4, WORST) for w in ("ai", "mixt") for i in SEEDS for s in (eco, MAX)]
        keys += [(n, x, .4, s, p, q0) for n in traces.NAMES for x in NEW
                 for s, p in ((E, OLD), (E, P4), (v2.V3, OLD), (eco, P4), (MAX, P4))]
        keys += [("conv", x, load, s, P4, q0) for load in LOADS for x in NEW
                 for s in (E, eco, MAX)]
        keys += [(n, x, .4, s, P4, WORST) for n in traces.NAMES for x in NEW for s in (eco, MAX)]
        # ipotezele noi: 5 W in loc de 1 W pentru stratul 3 oprit si pentru stratul 2
        high = replace(P4, quantum_w=5.0, mol_w=5.0)
        keys += [(n, x, .4, s, high, q0) for n in traces.NAMES for x in NEW for s in (E, eco, MAX)]
        keys = list(dict.fromkeys(keys))
        res.update(zip(keys, pool.map(job, keys, chunksize=4)))
    print("Eco ales:", best.name)
    assert eco == ECO, "explorarea alege alta editie: actualizeaza ECO"

    # H9a: sarcini sintetice
    rows, tex = [], []
    show = ((v2.V3, OLD, q0, "VdoC-3"), (eco, P4, q0, "VdoC-4 Eco"), (MAX, P4, q0, "VdoC-4 Max"))
    for s, p, q, name in show:
        cells = []
        for w in ("ai", "zk", "mixt", "suprasarcina"):
            r = [res[w, i, 0, s, p, q] for i in SEEDS]
            out = [name, w]
            for ref in (P4, OLD):
                sv = [100 * (1 - a["j_per_work"] / res[w, i, 0, E, ref, q0]["j_per_work"])
                      for a, i in zip(r, SEEDS)]
                out += [st.mean(sv), ci95(sv)]
            rows.append((*out, max(a["delay_ms"] for a in r), max(a["peak_w"] for a in r),
                         max(a["tmax_c"] for a in r)))
            cells.append(f"{num(out[2])} $\\pm$ {num(out[3])}")
        tex.append((name, *cells))
    write_csv("v6_energie.csv", ("configuratie", "sarcina", "economie_vs_Estea_pct", "ic95",
              "economie_vs_E_pct", "ic95_E", "intarziere_max_ms", "varf_w", "tmax_c"), rows)
    write_tex("v6_energie.tex", tex)

    # H9b: urme reale, ferestre noi
    rows, tex = [], []
    for n in traces.NAMES:
        e = [res[n, x, .4, E, P4, q0] for x in NEW]
        e0 = [res[n, x, .4, E, OLD, q0] for x in NEW]
        tex.append((n, "E*", "--", num(watts(e), 0), num(delay(e), 0)))
        for s, p, q, name in (*show, (eco, high, q0, "Eco 5 W"), (MAX, high, q0, "Max 5 W"),
                              (eco, P4, WORST, "Eco pesimist"), (MAX, P4, WORST, "Max pesimist")):
            r = [res[n, x, .4, s, p, q] for x in NEW]
            ref = [res[n, x, .4, E, high, q0] for x in NEW] if p is high else e
            sv = 100 * (1 - j_per_work(r) / j_per_work(ref))
            lo, hi = boot(ref, r)
            rows.append((n, name, sv, lo, hi, 100 * (1 - j_per_work(r) / j_per_work(e0)),
                         watts(ref), watts(r), delay(ref), delay(r), max(a["peak_w"] for a in r)))
            if q is q0 and p is not high:
                tex.append(("", name, f"{num(sv)} [{num(lo)}; {num(hi)}]",
                            num(watts(r), 0), num(delay(r), 0)))
    write_csv("v6_urme.csv", ("urma", "configuratie", "economie_vs_Estea_pct", "ic_jos", "ic_sus",
              "economie_vs_E_pct", "putere_ref_w", "putere_w", "intarziere_ref_ms",
              "intarziere_ms", "varf_w"), rows)
    write_tex("v6_urme.tex", tex)

    # H9d: cost total la aceeasi sarcina
    rows, fig = [], []
    for load in LOADS:
        line = [100 * load]
        for s in (E, eco, MAX):
            rs = [res["conv", x, load, s, P4, q0] for x in NEW]
            t = total5(s, watts(rs))
            rows.append((load, s.name, price(s), watts(rs), t, delay(rs), sum(r["left"] for r in rs)))
            line.append(t)
        fig.append(line)
    write_csv("v6_cost.csv", ("sarcina", "configuratie", "pret_usd", "putere_w",
              "cost_5_ani_usd", "intarziere_ms", "rest"), rows)
    at40 = {r[1]: r for r in rows if r[0] == .4}
    write_tex("v6_cost.tex", [
        (label, *(num(f(at40[s.name]), 0) for s in (E, eco, MAX))) for label, f in (
            ("module AI", lambda r: {"E": 4, eco.name: eco.m, MAX.name: MAX.m}[r[1]]),
            ("preț de vânzare (\\$)", lambda r: r[2]), ("putere medie (W)", lambda r: r[3]),
            ("energie, 5 ani (\\$)", lambda r: r[4] - r[2]), ("cost total, 5 ani (\\$)", lambda r: r[4]))])
    write_csv("v6_cost_grafic.csv", ("sarcina", "e", "eco", "max"), fig)
    sens = []
    for name, cc in [("reference", c)] + [
            (f"{k}={x:g}", replace(c, **{k: x})) for k, xs in (
                ("markup", (1.5, 5.)), ("kwh_usd", (.1, .3)), ("d0", (.05, .2))) for x in xs]:
        w = {s.name: watts([res["conv", x, .4, s, P4, q0] for x in NEW]) for s in (E, eco, MAX)}
        t = {s.name: price(s, cc) + cost.energy_usd(cc, w[s.name]) for s in (E, eco, MAX)}
        sens.append((name, *(100 * (1 - t[s.name] / t["E"]) for s in (eco, MAX))))
    write_csv("v6_cost_sens.csv", ("varianta", "eco_pct", "max_pct"), sens)

    for f in ("editii", "energie", "urme", "cost", "cost_sens"):
        print("==", f, "\n" + (OUT / f"v6_{f}.csv").read_text())


if __name__ == "__main__":
    static()
    if sys.argv[1:] != ["static"]:
        main()
