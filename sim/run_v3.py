"""Experimentele H5-H6 -> results/v3_*    (python3 -m sim.run_v3)"""
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from . import cost, traces, v2
from .model import PROFILES
from .run import OUT, num, write_csv, write_tex

DT, SECONDS = 0.005, 60.0
STARTS = [60 + 290 * k for k in range(12)]        # secunde de la inceputul urmei
CONFIGS = {"E": v2.Strategy(), "VdoC-3": v2.V3}
CASES = [(0.4, 8.0), (0.2, 8.0), (0.6, 8.0), (0.4, 1.0), (0.4, 32.0)]


def job(key):
    name, load, gen, start, conf = key
    tr = traces.demand(name, start, SECONDS, DT, load, gen)
    return v2.simulate(CONFIGS[conf], PROFILES["datacenter"], tr, DT)


def j_per_work(rs):
    return sum(r["energy_j"] for r in rs) / sum(r["work"] for r in rs)


def boot(a, b, n=4000):
    """Interval de 95% al economiei, prin reesantionarea ferestrelor."""
    rng, out = random.Random(0), []
    for _ in range(n):
        k = [rng.randrange(len(a)) for _ in a]
        out.append(100 * (1 - j_per_work([b[i] for i in k])
                          / j_per_work([a[i] for i in k])))
    out.sort()
    return out[int(0.025 * n)], out[int(0.975 * n)]


def main():
    OUT.mkdir(exist_ok=True)
    keys = [(n, load, g, s, c) for load, g in CASES for n in traces.NAMES
            for s in STARTS for c in CONFIGS]
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(keys, pool.map(job, keys, chunksize=4)))

    rows, tex, power = [], [], {}
    for load, g in CASES:
        for n in traces.NAMES:
            e, v = ([res[n, load, g, s, c] for s in STARTS] for c in CONFIGS)
            save = 100 * (1 - j_per_work(v) / j_per_work(e))
            lo, hi = boot(e, v)
            delay = [sum(r["delay_ms"] * r["work"] for r in x)
                     / sum(r["work"] for r in x) for x in (e, v)]
            watts = [sum(r["energy_j"] for r in x) / SECONDS / len(x) for x in (e, v)]
            left = [sum(r["left"] for r in x) for x in (e, v)]
            power[n, load, g] = watts
            rows.append((n, load, g, save, lo, hi, *delay, *watts, *left,
                         max(r["peak_w"] for r in e + v)))
            tex.append((n, num(100 * load, 0), num(g, 0),
                        f"{num(save)} [{num(lo)}; {num(hi)}]",
                        *(num(x, 0) for x in (*watts, *delay))))
    write_csv("v3_urme.csv", ("urma", "sarcina_medie", "cost_token_generat",
              "economie_pct", "ic_jos", "ic_sus", "intarziere_e_ms",
              "intarziere_v_ms", "putere_e_w", "putere_v_w", "rest_e", "rest_v",
              "varf_w"), rows)
    write_tex("v3_urme.tex", tex)

    # Figura: o ora de cerere, medie pe 10 s
    for n in traces.NAMES:
        x = traces.load(n, 8.0)
        write_csv(f"v3_cerere_{n}.csv", ("min", "cerere"), [
            (round(i / 240, 3), round(sum(x[i:i + 40]) / 40, 3))
            for i in range(0, len(x) - 39, 40)])

    # Module ramase: debit sustinut
    flat = replace(PROFILES["datacenter"], nominal_w=800.0, boost_w=800.0)
    rate = {c: {k: v2.sustained(s, flat, alive=k)
                for k in range((8 if s.wide else 4) + 1)} for c, s in CONFIGS.items()}
    write_csv("v3_degradare.csv", ("configuratie", "module", "debit", "putere_w"),
              [(c, k, x[0], x[4]) for c, r in rate.items() for k, x in r.items()])
    for c, r in rate.items():
        write_csv(f"v3_degradare_{c.lower()}.csv", ("defecte", "debit"),
                  [(max(r) - k, round(100 * x[0] / r[max(r)][0], 2))
                   for k, x in r.items()][::-1])

    c = cost.CostParams()
    dies = [(a, cost.die_yield(c, x), cost.die_cost(c, x)) for a, x in (
        ("modul AI", c.ai_cm2), ("CPU", c.cpu_cm2), ("ZK", c.zk_cm2),
        ("E monolitic", 8.0))]
    write_csv("v3_cipuri.csv", ("cip", "randament", "cost_usd"), dies)

    def verdict(c, load=0.4, v3=None):
        a = cost.chip_cost(c, 4)
        b = cost.chip_cost(c, 8, 1, True)
        pe, pv = power["conv", load, 8.0]
        e, v = rate["E"][4], v3 or rate["VdoC-3"][8]
        # cipurile cu 7 module bune se vand la acelasi pret: debitul lor mediu
        y7 = 1 - cost.assembly_yield(c, 8, 0) / cost.assembly_yield(c, 8, 1)
        rv = v[0] if v3 else (1 - y7) * v[0] + y7 * rate["VdoC-3"][7][0]
        ta = cost.total_per_rate(c, a, e[4], e[0])
        tb = cost.total_per_rate(c, b, v[4], rv)
        return a, b, cost.payback_years(c, b - a, pe - pv), ta, tb, 100 * (1 - tb / ta)

    a, b, pay, ta, tb, win = verdict(c)
    write_csv("v3_cost.csv", ("marime", "E", "VdoC-3"), [
        ("randament_asamblare_fara_rezerva", cost.assembly_yield(c, 4, 0),
         cost.assembly_yield(c, 8, 0)),
        ("randament_asamblare_folosit", cost.assembly_yield(c, 4, 0),
         cost.assembly_yield(c, 8, 1)),
        ("cost_fabricatie_usd", a, b), ("pret_usd", c.markup * a, c.markup * b),
        ("energie_5_ani_conv40_usd", *(cost.energy_usd(c, w)
                                       for w in power["conv", 0.4, 8.0])),
        ("amortizare_ani", "", pay), ("cost_total_pe_debit_usd", ta, tb),
        ("castig_pe_debit_pct", "", win)])
    write_tex("v3_cost.tex", [
        ("cost de fabricație (\\$)", num(a, 0), num(b, 0)),
        ("preț de vânzare (\\$)", num(c.markup * a, 0), num(c.markup * b, 0)),
        ("energie, 5 ani (\\$)", *(num(cost.energy_usd(c, w), 0)
                                  for w in power["conv", 0.4, 8.0])),
        ("cost pe debit, 5 ani (\\$)", num(ta, 0), num(tb, 0))])
    from .run_v2 import WORST
    worst = v2.sustained(v2.V3, flat, q=WORST)
    sens = [("reference", c, None)] + [
        (f"{k}={x:g}", replace(c, **{k: x}), None) for k, xs in (
            ("d0", (.05, .2)), ("bond_yield", (.97, .998)), ("extra_usd", (200., 1000.)),
            ("markup", (1.5, 5.)), ("kwh_usd", (.1, .3)), ("ai_cm2", (1., 2.5)))
        for x in xs] + [("pesimist", c, worst)]
    out = [(k, *(verdict(cc, v3=w)[i] for i in (2, 5))) for k, cc, w in sens]
    write_csv("v3_cost_sens.csv", ("varianta", "amortizare_ani", "castig_pe_debit_pct"), out)
    write_tex("v3_cost_sens.tex", [
        (r"\texttt{%s}" % k, num(out[i][1]), num(out[i + 1][1]),
         num(out[i][2]), num(out[i + 1][2]))
        for i, k in ((1, "d0"), (3, r"bond\_yield"), (5, r"extra\_usd"),
                     (7, "markup"), (9, r"kwh\_usd"), (11, r"ai\_cm2"))])
    for f in ("urme", "degradare", "cipuri", "cost", "cost_sens"):
        print("==", f, "\n" + (OUT / f"v3_{f}.csv").read_text())


if __name__ == "__main__":
    main()
