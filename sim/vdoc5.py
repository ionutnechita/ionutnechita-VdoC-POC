"""VdoC-5, tinta 2029 (H12) -> results/v9_*    (python3 -m sim.vdoc5)

Unitatea de performanta clasica este un EPYC 9996 "Venice" (600 W).
"""
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

from . import classic as cl
from .run import OUT, num, write_csv, write_tex
from .run_v6 import P4, SET_W

VENICE = 8 * cl.TILE                               # in unitati Xeon 6767P
SUCCESSOR = 1.15 * 1.2                             # Venice pe A14: viteza x densitate
PACK, OTHER_CM2 = 0.8, 3.0                         # acoperirea discului; ZK si decodor
AI_CM2, CPU_CM2 = 1.5, 1.55


@dataclass(frozen=True)
class Tech:
    power: float = 0.7        # A14 fata de N2, aceeasi viteza
    density: float = 1.2
    speed: float = 1.25       # blocuri reconfigurabile: viteza pe chiplet
    eff: float = 1.5          # ... si lucru pe joule, in nuclee
    area: float = 1.25        # ... si aria lor
    comm: float = 1.0         # energia memoriei si a retelei
    disc_mm: float = 90.0

    @property
    def usable(self):
        return PACK * math.pi * (self.disc_mm / 20) ** 2


NOW = Tech(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 70.0)
SMALL = replace(Tech(), speed=1.6, eff=1.6)


def tiles(t, n_ai=0):
    room = t.usable - (n_ai * AI_CM2 / t.density + OTHER_CM2 if n_ai else 0)
    return int(room / (CPU_CM2 / t.density * t.area))


class Chip5(cl.Mixed):
    def __init__(self, t, n_ai, n_cpu, p=P4):
        super().__init__(n_ai, n_cpu, p)
        self.t = t
        k = t.power * t.speed / t.eff
        self.dyn = [d * (t.power if i < n_ai else k) for i, d in enumerate(self.dyn)]
        self.leak = [x * t.power * (1 if i < n_ai else t.area) for i, x in enumerate(self.leak)]

    def total(self, freq, busy, temp, guard, over):
        """Ca v2.Chip.total, dar traficul CPU creste cu viteza, iar `comm` il ieftineste."""
        zp = [self.zone(i, freq[i], busy[i], temp[i], guard[i]) for i in range(self.n)]
        q = self.q
        work = sum(b * f * (self.t.speed if i >= self.n_ai else 1)
                   for i, (b, f) in enumerate(zip(busy, freq))) / 6
        near = 1 - q.near_hit + q.near_hit * q.near_cost
        uncore = 55 - 45 * q.uncore_eff * max(0.0, 1 - work) + (70 * near + 65) * work
        return (sum(zp) + self.t.comm * uncore + over) * (1 + self.p.loss), zp


def classic(t, n_ai=0, cap=SET_W, n=None):
    """(fata de Venice, chipleturi, frecventa, putere, temperatura)."""
    n = n or tiles(t, n_ai)
    x = cl.best(Chip5(t, n_ai, n), "cpu", cap)
    return x[0] * t.speed * cl.TILE / VENICE, n, x[1], x[3], x[4]


def data(t, cover, **kw):
    return classic(t, cap=SET_W * (1 - cl.ACCEL_W), **kw)[0] * cl.amdahl(cover, cl.ACCEL)


def both(t):
    return classic(t)[0], data(t, .58)


def at_cap(w):
    return classic(Tech(), cap=float(w))[0]


def main():
    OUT.mkdir(exist_ok=True)
    base = Tech()
    steps = [("9 chipleturi, azi", NOW, 9), ("+ disc de 90 mm", replace(NOW, disc_mm=90.0), None),
             ("+ proces A14", replace(base, speed=1., eff=1., area=1.), None),
             ("+ reconfigurare (VdoC-5)", base, None),
             ("reconfigurare optimistă", SMALL, None),
             ("+ comunicație la jumătate", replace(SMALL, comm=.5), None)]
    rows, tex = [], []
    for name, t, n in steps:
        g = classic(t, n=n)
        d = [data(t, c, n=n) for c in cl.COVER]
        rows.append((name, g[1], 32 * g[1], g[2], g[0], *d, g[3], g[4]))
        tex.append((name, str(g[1]), num(g[2], 2), num(g[0]), f"{num(d[0])}--{num(d[1])}"))
    write_csv("v9_pasi.csv", ("pas", "chipleturi", "nuclee", "frecventa", "general",
              "date_58", "date_68", "putere_w", "tmax_c"), rows)
    write_tex("v9_pasi.tex", tex)

    n = tiles(base, 8)
    vib = Chip5(base, 8, n)
    ai, cpu = cl.best(vib, "ai", SET_W), classic(base, 8)
    shared = vib.steady(0, 0, 0, 0)[0]
    half = shared + (SET_W - shared) / 2
    fix = cl.best(vib, "ai", half)[0], classic(base, 8, cap=half)[0]
    write_csv("v9_vibrant.csv", ("sarcina", "adaptiv", "fix", "castig_pct", "frecventa", "putere_w"), [
        ("ai", ai[0], fix[0], 100 * (ai[0] / fix[0] - 1), ai[1], ai[3]),
        ("clasic", cpu[0], fix[1], 100 * (cpu[0] / fix[1] - 1), cpu[2], cpu[3])])

    names, techs = ["base"], [base]
    for k, xs in (("power", (.8, .65)), ("speed", (1.1, 1.6)), ("eff", (1.2, 1.8)), ("area", (1.5, 1.1)),
                  ("comm", (1.3, .5)), ("disc_mm", (70., 110.))):
        for x in xs:
            names.append(f"{k}={x:g}")
            techs.append(replace(base, **{k: x}))
    watts, cuts = (600, 740, 800, 1000, 1200, 1400, 1600, 2000), (1., .7, .5, .4, .3, .2)
    with ProcessPoolExecutor(max_workers=4) as pool:
        a = pool.map(both, techs)
        b = pool.map(at_cap, watts)
        c = pool.map(both, [replace(t, comm=x) for x in cuts for t in (base, SMALL)])
        sens = [(n, *x) for n, x in zip(names, a)]
        caps, comm = list(zip(watts, b)), [x[0] for x in c]
    write_csv("v9_comunicatie.csv", ("energie_comunicatie", "baza", "optimist"),
              list(zip(cuts, comm[::2], comm[1::2])))
    write_csv("v9_sens.csv", ("varianta", "general", "date_58"), sens)
    write_tex("v9_sens.tex", [(r"\texttt{%s}" % a.replace("_", r"\_").split("=")[0], num(b), num(e), num(c), num(f))
                              for (a, b, c), (_, e, f) in zip(sens[1::2], sens[2::2])])
    # puterea la care programele generale ajung la 4 x Venice, cu acelasi disc
    write_csv("v9_putere.csv", ("plafon_w", "general"), caps)
    g = classic(base)
    print(f"disc util {base.usable:.1f} cm2; Vibrant: {n} chipleturi CPU; H12d {g[0] / SUCCESSOR:.2f}")
    for f in ("pasi", "vibrant", "sens", "putere", "comunicatie"):
        print("==", f, "\n" + (OUT / f"v9_{f}.csv").read_text())


if __name__ == "__main__":
    main()
