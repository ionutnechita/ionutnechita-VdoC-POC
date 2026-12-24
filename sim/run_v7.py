"""AI si dovezi ZK simultan, experimentele H10 -> results/v7_*  (python3 -m sim.run_v7)

Timpul unei dovezi vine din zkPHIRE (arXiv 2508.16738, tabelele IV si VII).
"""
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from . import cost, traces, v2
from .run import OUT, num, write_csv, write_tex
from .run_v2 import WORST
from .run_v3 import DT, SECONDS
from .run_v6 import DC, MAX, NEW, P4, P4Q, SET_W, at, price, watts

# dovada zkEVM pe 294 mm2 x (timp pe 75 mm2 / timp pe 294 mm2, la 2^24 porti)
PROOF_S = 0.828948 * 477.377 / (207.673 / 2)
# urma `code` are 3436 s; ultima fereastra este mutata ca sa fie completa
WINDOWS = [min(x, 3436 - 60) for x in NEW]
SLOT_S, DEADLINE_S, PACE_S = 12.0, 10.0, 9.0
LOAD = 0.8
ZKED = replace(MAX, name="VdoC-4 ZK", tiles=7, zks=3)
ORDERS = {"AI, ZK, CPU": "a|z|c", "ZK, AI, CPU": "z|a|c", "AI și ZK împreună": "az|c"}


def add_proofs(trace, dt, proofs, paced, work=PROOF_S):
    """Adauga `proofs` dovezi la inceputul fiecarui interval de 12 s."""
    slot, spread = round(SLOT_S / dt), round(PACE_S / dt) if paced else 1
    out = [[*r[:5], 0.0] for r in trace]
    for start in range(0, len(out), slot):
        for i in range(start, start + spread):
            out[i][5] = proofs * work / (spread * dt)
    return out


def latencies(trace, log, dt):
    """Timpul de la inceputul intervalului pana la golirea cozii ZK."""
    slot, out = round(SLOT_S / dt), []
    for start in range(0, len(trace), slot):
        last = max(i for i in range(start, start + slot) if trace[i][5] > 0)
        end = next((i for i in range(last, start + slot) if log[i] < 1e-9), None)
        out.append(math.inf if end is None else (end + 1 - start) * dt)
    return out


def job(key):
    name, start, load, s, proofs, paced, work, q = key
    if name is None:                                  # doar dovezi: AI oprit
        tr = [[0.0] * 4 + [0.1, 0.0]] * round(SECONDS / DT)
    else:
        tr = traces.demand(name, start, SECONDS, DT, load)
    tr, log = add_proofs(tr, DT, proofs, paced, work), []
    r = v2.simulate(s, DC, tr, DT, P4Q if name else P4, q, log)
    r["lat"] = latencies(tr, log, DT) if proofs else []
    # intarzierea doar pentru AI si CPU: scade restanta ZK
    zk = proofs * work * SECONDS / SLOT_S
    r["ai_delay_ms"] = (r["delay_ms"] * r["work"] - 1000 * sum(log) * DT) / (r["work"] - zk)
    return r


def main():
    OUT.mkdir(exist_ok=True)
    q0, w = v2.V2Params(), PROOF_S
    keys = [(n, x, LOAD, MAX, 0, False, w, q0) for n in traces.NAMES for x in WINDOWS]
    keys += [(n, x, LOAD, replace(MAX, order=o), 1, pace, w, q0) for n in traces.NAMES for x in WINDOWS
             for o in ORDERS.values() for pace in (False, True)]
    keys += [("conv", x, LOAD, MAX, 1, pace, w * k, q0) for x in WINDOWS for k in (.5, 1.5, 2.)
             for pace in (False, True)]
    keys += [(n, x, LOAD, ZKED, k, True, w, q0) for n in traces.NAMES for x in WINDOWS for k in (0, 3)]
    keys += [(None, 0, 0, s, k, pace, w, q0) for s in (MAX, ZKED) for k in range(s.zks + 1)
             for pace in (False, True)]
    keys = list(dict.fromkeys(keys))
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(keys, pool.map(job, keys, chunksize=4)))

    def get(n, s, proofs, pace, work=w):
        return [res[n, x, LOAD, s, proofs, pace, work, q0] for x in WINDOWS]

    def ai_delay(rs):
        k = [r["work"] for r in rs]
        return sum(r["ai_delay_ms"] * a for r, a in zip(rs, k)) / sum(k)

    rows, tex = [], []
    for n in traces.NAMES:
        base = get(n, MAX, 0, False)
        rows.append((n, "fara dovezi", "", watts(base), ai_delay(base), "", "", ""))
        tex.append((n, "fără dovezi", num(watts(base), 0), num(ai_delay(base), 1), "--", "--"))
        for label, o in ORDERS.items():
            for pace in (False, True):
                rs = get(n, replace(MAX, order=o), 1, pace)
                lat = [x for r in rs for x in r["lat"]]
                extra = (watts(rs) - watts(base)) * SLOT_S
                rows.append((n, label, "ritm" if pace else "rapid", watts(rs), ai_delay(rs),
                             max(lat), sum(lat) / len(lat), extra))
                if o == "a|z|c" or not pace:
                    tex.append(("", ("ritm 9 s" if pace else label), num(watts(rs), 0),
                                num(ai_delay(rs), 1), num(max(lat)) if max(lat) < 12 else "$>$12",
                                num(extra, 0) if n == "conv" else "--"))   # pe `code` AI-ul e saturat
    write_csv("v7_coexistenta.csv", ("urma", "ordine", "mod", "putere_w", "intarziere_ai_ms",
              "latenta_max_s", "latenta_medie_s", "energie_pe_dovada_j"), rows)
    write_tex("v7_coexistenta.tex", tex)

    base, rows = watts(get("conv", MAX, 0, False)), []
    for k in (.5, 1., 1.5, 2.):
        for pace in (False, True):
            rs = get("conv", MAX, 1, pace, w * k if k != 1 else w)
            rows.append((k, w * k, "ritm" if pace else "rapid", max(x for r in rs for x in r["lat"]),
                         (watts(rs) - base) * SLOT_S))
    write_tex("v7_dimensiune.tex", [
        (num(a[1]), num(a[3]), num(a[4], 0), num(b[4], 0), num(100 * (1 - b[4] / a[4])))
        for a, b in zip(rows[::2], rows[1::2])])
    write_csv("v7_dimensiune.csv", ("factor", "lucru_s", "mod", "latenta_max_s", "energie_j"), rows)

    # Frontiera la 740 W: debit AI in functie de dovezi pe minut
    rows = []
    for s in (MAX, ZKED):
        for f in (0.0, .2, .4, .6, .8, 1.0):
            x = v2.sustained(s, at(SET_W), P4Q, zk_load=f)
            rows.append((s.name, f, 60 * f * s.zks / w, x[0], x[4]))
        x = v2.sustained(s, at(SET_W), P4Q, WORST, zk_load=1.0)
        rows.append((s.name + " pesimist", 1.0, 60 * s.zks / w, x[0], x[4]))
    write_csv("v7_frontiera.csv", ("editie", "sarcina_zk", "dovezi_pe_minut", "debit_ai", "putere_w"), rows)
    for s, slug in ((MAX, "max"), (ZKED, "zk")):
        write_csv(f"v7_frontiera_{slug}.csv", ("dovezi", "ai"),
                  [(r[2], r[3]) for r in rows if r[0] == s.name])

    front = {(r[0], r[1]): r for r in rows}
    rows = []
    for s in (MAX, ZKED):
        for k in range(1, s.zks + 1):
            for pace in (False, True):
                r = res[None, 0, 0, s, k, pace, w, q0]
                rows.append((s.name, k, "ritm" if pace else "rapid", watts([r]),
                             watts([r]) * SLOT_S / k, max(r["lat"])))
    # regim continuu, ZK la maximum si AI oprit
    for s in (MAX, ZKED):
        c = v2._sustained(s, at(SET_W), P4, q0, 1, zk_load=1.0)
        tr = [[0.0] * 4 + [0.1, float(s.zks)]] * round(SECONDS / DT)
        r = v2.simulate(s, DC, tr, DT, P4, q0)
        assert c and r["left"] < 1e-6
        rows.append((s.name, 60 * s.zks / w, "continuu", watts([r]), watts([r]) * w / s.zks, ""))
    ends = {r[0]: r for r in rows if r[2] == "continuu"}
    write_csv("v7_dovezi.csv", ("editie", "dovezi_pe_interval", "mod", "putere_w",
              "energie_pe_dovada_j", "latenta_max_s"), rows)

    rows = []
    for n in traces.NAMES:
        a, b = get(n, ZKED, 0, True), get(n, ZKED, 3, True)
        rows.append((n, watts(a), watts(b), ai_delay(a), ai_delay(b),
                     max(x for r in b for x in r["lat"]), (watts(b) - watts(a)) * SLOT_S / 3))
    write_csv("v7_editie.csv", ("urma", "putere_fara", "putere_cu", "intarziere_fara_ms",
              "intarziere_cu_ms", "latenta_max_s", "energie_pe_dovada_j"), rows)
    c = cost.CostParams()
    # 7 module + 3 ZK: doua chipleturi ZK in plus, un modul AI in minus
    y = c.bond_yield ** 4 * (c.bond_yield ** 7 + 7 * (1 - c.bond_yield) * c.bond_yield ** 6)
    parts = (7 * cost.die_cost(c, c.ai_cm2) + cost.die_cost(c, c.cpu_cm2)
             + 3 * cost.die_cost(c, c.zk_cm2) + c.carrier_usd + 11 * c.bond_usd + c.extra_usd)
    cost_of = {MAX.name: price(MAX), ZKED.name: c.markup * parts / y}
    area = {s.name: s.m * c.ai_cm2 + c.cpu_cm2 + s.zks * c.zk_cm2 for s in (MAX, ZKED)}
    write_csv("v7_pret.csv", ("editie", "pret_usd", "arie_cm2"),
              [(k, cost_of[k], area[k]) for k in cost_of])
    write_tex("v7_editie.tex", [(label, *(num(f(s), d) for s in (MAX, ZKED))) for label, d, f in (
        ("siliciu de calcul (cm$^2$)", 1, lambda s: area[s.name]),
        ("preț estimat (\\$)", 0, lambda s: cost_of[s.name]),
        ("debit AI, fără dovezi", 2, lambda s: front[s.name, 0.0][3]),
        ("debit AI, ZK la maximum", 2, lambda s: front[s.name, 1.0][3]),
        ("dovezi pe minut, maximum", 1, lambda s: front[s.name, 1.0][2]),
        ("J pe dovadă, AI oprit", 0, lambda s: ends[s.name][4]))])
    print("dovada:", w, "s")
    for f in ("coexistenta", "dimensiune", "frontiera", "dovezi", "editie", "pret"):
        print("==", f, "\n" + (OUT / f"v7_{f}.csv").read_text())


if __name__ == "__main__":
    main()
