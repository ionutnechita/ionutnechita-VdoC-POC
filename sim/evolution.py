"""De la VdoC-1 la VdoC-5, cu aceeasi masura -> results/v19_*    (python3 -m sim.evolution)

E este punctul de plecare. Comparatie descriptiva, fara ipoteza noua. Regimul stabil ruleaza doar AI.
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from . import classic as cl
from . import cost, cost5, lifetime, v2
from . import memory as mem
from . import vdoc5 as v5
from .run import OUT, num, write_csv, write_tex
from .run_v3 import j_per_work
from .run_v6 import DC, EXTRA, MAX, NEW, OLD, P4, SET_W, E, job

Q = v2.V2Params()
V1 = v2.Strategy("VdoC-1", adapt=True)
VERSIONS = (("E", E, OLD, Q), ("VdoC-1", V1, OLD, replace(Q, t_target=OLD.t_target)), ("VdoC-2", v2.FULL, OLD, Q),
            ("VdoC-3", v2.V3, OLD, Q), ("VdoC-4", MAX, P4, Q))
A14 = v5.Tech()
TODAY = replace(A14, power=1.0, density=1.0)       # acelasi VdoC-5, fara castigul procesului A14
VIBRANT = (("VdoC-5", A14), ("VdoC-5, fără A14", TODAY))


def chip(name):
    """(cip, numar de module AI, sarcina se poate muta)"""
    for n, s, p, q in VERSIONS:
        if n == name:
            return v2.Chip(s, DC, p, q), s.m, s.pool
    t = dict(VIBRANT)[name]
    return mem.Chip3D(t, 8, v5.tiles(t, 8), mem.BASE), 8, True


def steady(c, k, f, busy=1.0):
    """(W, temperatura maxima) cu k module AI la frecventa f, restul cipului in repaus."""
    p, freq = c.p, [f] * k + [c.fmin] * (c.n - k)
    use = [busy] * k + [0.0] * (c.n - k)
    temp, flow = [60.0] * c.n, [c.flow0] * c.n
    for _ in range(60):
        w, zp = c.total(freq, use, temp, [c.guard(t) for t in temp], c.overhead(flow))
        if c.s.adapt:
            flow = [(a + b) / 2 for a, b in zip(flow, c.new_flow(zp))]
        temp = [min(150.0, (t + c.coolant + x / (p.g_base + p.g_flow * y ** .8)) / 2)
                for t, x, y in zip(temp, zp, flow)]
    return w, max(temp)


def watts_for(c, m, pool, load):
    """Puterea minima pentru un debit AI dat."""
    out = []
    for k in range(1, m + 1) if pool else (m,):
        f = max(c.fmin, load / k)
        if f <= 1:
            w, t = steady(c, k, f, load / k / f)
            if t <= c.p.t_max:
                out.append(w)
    return min(out)


def most(c, m, pool, cap=SET_W):
    """(debit AI maxim, W) sub plafon."""
    out = (0.0, 0.0)
    for k in range(1, m + 1) if pool else (m,):
        def fits(f):
            w, t = steady(c, k, f)
            return w <= cap and t <= c.p.t_max
        lo, hi = c.fmin, 1.0
        if not fits(lo):
            continue
        if fits(hi):
            lo = hi
        for _ in range(14 if lo < hi else 0):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fits(mid) else (lo, mid)
        out = max(out, (k * lo, steady(c, k, lo)[0]))
    return out


def point(name):
    c, m, pool = chip(name)
    return (*most(c, m, pool), *(watts_for(c, m, pool, x) for x in (1.0, 2.0, 4.0)))


def general(name):
    """Programe generale, fata de un EPYC Venice; pana la VdoC-4 exista un chiplet de 32 de nuclee."""
    if name not in dict(VIBRANT):
        return cl.TILE / v5.VENICE
    c, _, _ = chip(name)
    x = cl.best(c, "cpu", SET_W)[0]
    return mem.bounded(x * c.t.speed * cl.TILE / v5.VENICE, mem.GENERAL, 1.0, mem.BASE, c.cm2)


def made(name):
    """Costul de fabricatie, $."""
    if name == "VdoC-5":
        return cost5.chip(cost5.C5(), v5.tiles(A14, 8), 8)["total"]
    s = next(s for n, s, _, _ in VERSIONS if n == name)
    extra = sum(x for f, x in EXTRA.items() if getattr(s, f))
    return cost.chip_cost(replace(cost.CostParams(), extra_usd=extra), s.m, int(s.m > 4), True)


def life(name):
    s = next(s for n, s, _, _ in VERSIONS if n == name)
    return lifetime.run(name, 400, 10, 15.0, config=(s, s.pool, lifetime.DEMAND))[10][0]


def main():
    OUT.mkdir(exist_ok=True)
    names = [v[0] for v in VERSIONS] + [n for n, _ in VIBRANT]
    jobs = [(k, x, 0.4, s, p, q) for k in ("conv", "code") for _, s, p, q in VERSIONS for x in NEW]
    with ProcessPoolExecutor(4) as pool:
        lf = pool.map(life, names[:5])
        pts, gen = pool.map(point, names), pool.map(general, names)
        res = list(pool.map(job, jobs, chunksize=2))
        lf, pts, gen = list(lf), dict(zip(names, pts)), dict(zip(names, gen))
    n = len(NEW)
    e = [j_per_work(res[i:i + n]) for i in range(0, len(res), n)]
    rows = []
    for i, name in enumerate(names):
        old = i < 5
        a = pts[name]
        rows.append((name, chip(name)[1], *a, 100 * (1 - a[4] / pts["E"][4]), *(
            (100 * (1 - e[i] / e[0]), 100 * (1 - e[5 + i] / e[5]), lf[i]) if old else ("",) * 3),
            gen[name], made(name) if name != names[-1] else ""))
    write_csv("v19_evolutie.csv", ("versiune", "module_ai", "debit_740", "putere_la_debit", "w_la_1", "w_la_2", "w_la_4",
                                   "economie_la_4_pct", "economie_conv_pct", "economie_code_pct", "debit_10_ani_pct",
                                   "general_vs_venice", "fabricatie_usd"), rows)

    def cell(x, d=1):
        return "--" if x == "" else num(x, d)
    write_tex("v19_evolutie.tex", [
        (r[0], str(r[1]), num(r[2]), num(r[5], 0), num(r[6], 0), "--" if r[0] == "E" else cell(r[8]),
         "--" if r[0] == "E" else cell(r[9]), cell(r[10]), num(r[11], 3 if r[11] < 1 else 1), cell(r[12], 0)) for r in rows[:6]])
    print((OUT / "v19_evolutie.csv").read_text())


if __name__ == "__main__":
    main()
