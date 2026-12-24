"""Profilul de 740 W continuu (H16) -> results/v13_*    (python3 -m sim.continuous)"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from . import cost, cost5, lifetime, v2
from . import classic as cl
from . import memory as mem
from . import vdoc5 as v5
from .run import OUT, num, write_csv, write_tex
from .run_v6 import DC, MAX, OLD, P4Q, SET_W, E, at, price

CONT = replace(at(SET_W), name="continuu")
SECONDS, DT = 600.0, 0.01
WARM = 45.0                                        # C, lichidul in varianta cu apa calda
SEVERE, MILD = 15.0, 30.0
T = v5.Tech()


def warm(profile, coolant):
    return replace(profile, ambient_c=coolant - 5.0)


def in_time(profile, s=MAX, p=P4Q):
    """Cerere AI peste capacitate, CPU si ZK la 30%: (debit AI, W mediu, varf W, temperatura)."""
    r = v2.simulate(s, profile, [(2.0,) * 4 + (0.3, 0.3)] * int(SECONDS / DT), DT, p)
    return r["work"] / r["seconds"] - 0.6, r["energy_j"] / r["seconds"], r["peak_w"], r["tmax_c"]


class Disc(mem.Chip3D):
    """VdoC-5 Clasic cu `n` chipleturi functionale; cm2 ramane al discului intreg."""

    def __init__(self, n, coolant=30.0):
        super().__init__(T, 0, n, mem.BASE)
        self.coolant = coolant
        self.cm2 = mem.area(T, 0, v5.tiles(T))

    def point(self, cap=SET_W):
        """(f, W, C) cu toate chipleturile pornite, sub plafon."""
        lo, hi, n = self.fmin, 1.0, self.m
        for _ in range(14):
            mid = (lo + hi) / 2
            w, t = self.steady(0, mid, 0, n)
            lo, hi = (mid, hi) if w <= cap and t <= self.p.t_max else (lo, mid)
        return lo, *self.steady(0, lo, 0, n)


def general(chip, f):
    return mem.bounded(chip.m * f * T.speed * cl.TILE / v5.VENICE, mem.GENERAL, 1.0, mem.BASE, chip.cm2)


def wear(p, f, t, guard):
    v = v2.voltage(p, f, guard)
    return t, v, f * v / 0.85, 1.0                 # activ tot timpul


def max_state(a, s=MAX, p=P4Q):
    k, coolant, cap = a
    x = v2._sustained(s, warm(at(cap), coolant), p, v2.V2Params(), k)
    c = v2.Chip(s, warm(at(cap), coolant), p)
    return x[0], wear(p, x[1], x[3], c.guard(x[3])), x[4]


def disc_state(a):
    n, coolant, cap = a
    c = Disc(n, coolant)
    f, w, t = c.point(cap)
    return general(c, f), wear(c.p, f, t, c.guard(t)), w, f


def age(a):
    """Viata la sarcina plina; `states[k]` = starea cu k unitati functionale."""
    name, eta, states, chips = a
    return lifetime.run(name, chips, 15, eta, cap={0: 0.0, **{k: s[0] for k, s in states.items()}},
                        cond={k: s[1] for k, s in states.items()})


def main():
    OUT.mkdir(exist_ok=True)
    full = v5.tiles(T)
    ks, ns = range(1, 9), range(1, full + 1)
    caps = (500.0, 650.0, SET_W)
    with ProcessPoolExecutor(max_workers=4) as pool:
        run = [pool.submit(in_time, *a) for a in ((CONT,), (DC,), (CONT, E, OLD), (DC, E, OLD))]
        ms = {(w, c): pool.map(max_state, [(k, c, w) for k in ks])
              for w, c in ((SET_W, 30.0), (SET_W, WARM), (500.0, 30.0), (650.0, 30.0))}
        ds = {(w, c): pool.map(disc_state, [(n, c, w) for n in ns])
              for w, c in ((SET_W, 30.0), (SET_W, WARM), (500.0, 30.0), (650.0, 30.0))}
        ms = {k: dict(zip(ks, x)) for k, x in ms.items()}
        ds = {k: dict(zip(ns, x)) for k, x in ds.items()}
        jobs = [(n, e, d[w, c], q) for n, d, q in (("Max", ms, 400), ("Clasic", ds, 200))
                for w, c in d for e in (SEVERE, MILD)]
        keys = [(n, w, c, e) for n, d in (("Max", ms), ("Clasic", ds)) for w, c in d for e in (SEVERE, MILD)]
        life = dict(zip(keys, pool.map(age, jobs)))
        # explorare, dupa aflarea rezultatului: E la sarcina plina si puterea la care Max trece de 95%
        extra = [("E", 740.0, {k: max_state((k, 30.0, SET_W), E, OLD) for k in range(1, 5)})]
        extra += [("Max", w, {k: max_state((k, 30.0, w)) for k in ks}) for w in (680.0, 700.0, 720.0)]
        more = list(pool.map(age, [(n, SEVERE, d, 400) for n, _, d in extra]))
        run = [x.result() for x in run]

    steady = ms[SET_W, 30.0][8][0]
    write_csv("v13_timp.csv", ("profil", "debit_ai", "putere_w", "varf_w", "tmax_c", "din_stationar_pct"),
              [(n, *r, 100 * r[0] / steady) for n, r in zip(("continuu", "datacenter", "E continuu", "E datacenter"), run)])
    write_csv("v13_explorare.csv", ("configuratie", "putere_w", "debit", "tmax_c", "ramas_5_ani", "ramas_10_ani"), [
        (n, d[max(d)][2], d[max(d)][0], d[max(d)][1][0], r[5][0], r[10][0]) for (n, _, d), r in zip(extra, more)])

    disc = Disc(full)
    rows = []
    for c in (30.0, WARM):
        m, d = ms[SET_W, c][8], ds[SET_W, c][full]
        ch = Disc(full, c)
        dram = [ch.dram_temp(d[3], "cpu", full, r) for r in (.2, .6)]
        rows.append((c, m[0], m[1][0], 100 * m[0] / steady, d[0], d[1][0],
                     100 * d[0] / ds[SET_W, 30.0][full][0], *dram))
    write_csv("v13_apa.csv", ("lichid_c", "max_debit", "max_tmax_c", "max_pct", "clasic_venice", "clasic_tmax_c",
              "clasic_pct", "dram_c", "dram_pesimist_c"), rows)

    write_csv("v13_viata.csv", ("configuratie", "putere_w", "lichid_c", "eta", "an", "ramas_pct", "cipuri_95_pct"),
              [(*k, y, *r[y][:2]) for k, r in life.items() for y in (0, 3, 5, 7, 10, 15)])
    write_tex("v13_viata.tex", [
        (n if i == 0 else "", num(w, 0), num(c, 0), *(num(life[n, w, c, SEVERE][y][0]) for y in (5, 10)),
         num(life[n, w, c, MILD][10][0])) for n in ("Max", "Clasic")
        for i, (w, c) in enumerate(((500.0, 30.0), (650.0, 30.0), (SET_W, 30.0), (SET_W, WARM)))])
    for n in ("Max", "Clasic"):
        write_csv(f"v13_viata_{n.lower()}.csv", ("an", *(f"w{w:.0f}" for w in caps), "cald"), [
            (y, *(life[n, w, 30.0, SEVERE][y][0] for w in caps), life[n, SET_W, WARM, SEVERE][y][0])
            for y in range(16)])

    # costul: pretul cipului, serverul si energia; racirea suplimentara care anuleaza avantajul fata de 500 W
    cc, c5 = cost.CostParams(), cost5.C5()
    pm, pd = price(MAX), c5.markup * cost5.chip(c5, full)["total"]
    rows, tex = [], []
    for name, fix, get in (
            ("Max, fără server", pm, lambda w: (ms[w, 30.0][8][0], ms[w, 30.0][8][2])),
            ("Max, cu server", pm + c5.venice_server, lambda w: (ms[w, 30.0][8][0], ms[w, 30.0][8][2])),
            ("VdoC-5 Clasic", pd + c5.server, lambda w: (ds[w, 30.0][full][0], ds[w, 30.0][full][2]))):
        x = [(*get(w), fix + cost.energy_usd(cc, get(w)[1])) for w in caps]
        per = [t / r for r, _, t in x]
        room = x[2][0] * per[0] - x[2][2]
        rows.append((name, *per, room))
        tex.append((name, *(num(p, 0) for p in per), num(room, 0)))
    write_csv("v13_cost.csv", ("configuratie", "usd_500", "usd_650", "usd_740", "racire_maxima_usd"), rows)
    write_tex("v13_cost.tex", tex)
    for f in ("timp", "apa", "explorare", "cost"):
        print("==", f, "\n" + (OUT / f"v13_{f}.csv").read_text())


if __name__ == "__main__":
    main()
