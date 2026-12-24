"""Costul lui VdoC-5 (H14) -> results/v11_*    (python3 -m sim.cost5)"""
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

from . import classic as cl
from . import cost
from . import memory as mem
from . import vdoc5 as v5
from .run import OUT, num, write_csv, write_tex
from .run_v6 import SET_W

T = v5.Tech()
CPU_CM2 = v5.CPU_CM2 / T.density * T.area
AI_CM2 = v5.AI_CM2 / T.density


@dataclass(frozen=True)
class C5:
    a14: float = 45000.0
    n2: float = 30000.0
    n6: float = 10000.0
    n5: float = 16988.0           # cipurile ZK, decodor si I/O ale lui VdoC-5
    d0: float = 0.1
    dram: float = 5000.0
    dram_d0: float = 0.05
    layers: int = 4
    layer_yield: float = 0.98
    layer_usd: float = 10.0
    bond_yield: float = 0.99
    bond_usd: float = 20.0
    disc: float = 800.0
    cooling: float = 1000.0
    markup: float = 3.0
    server: float = 8000.0
    venice_list: float = 14904.0
    venice_pack: float = 150.0
    venice_server: float = 5000.0
    h100: float = 30000.0
    idle: float = 0.3
    nre: float = 725e6
    kwh: float = 0.20

    @property
    def base(self):
        return cost.CostParams(kwh_usd=self.kwh)

    def die(self, cm2, wafer, d0=None):
        return cost.die_cost(cost.CostParams(wafer_usd=wafer, d0=self.d0 if d0 is None else d0), cm2)

    def energy(self, watts):
        return cost.energy_usd(self.base, watts)


def stacked(c, cm2):
    """Chiplet A14 cu straturile DRAM lipite, functional."""
    parts = c.die(cm2, c.a14) + c.layers * (c.die(cm2, c.dram, c.dram_d0) + c.layer_usd)
    return parts / c.layer_yield ** c.layers


def spares(n):
    return round(n / 15)


def chip(c, n_cpu, n_ai=0):
    """Costul de fabricatie, pe componente si total."""
    n, s = n_cpu + n_ai, spares(n_cpu + n_ai)
    y = c.bond_yield
    ok = sum(math.comb(n, k) * (1 - y) ** k * y ** (n - k) for k in range(s + 1)) * y ** 2
    logic = n_cpu * c.die(CPU_CM2, c.a14) + n_ai * c.die(AI_CM2, c.a14)
    tiles = n_cpu * stacked(c, CPU_CM2) + n_ai * stacked(c, AI_CM2)
    rest = 2 * c.die(1.5, c.n5) + (n + 2) * c.bond_usd + c.disc + c.cooling
    return {"logica": logic, "dram": tiles - logic, "rest": rest, "asamblare": (tiles + rest) * (1 / ok - 1),
            "total": (tiles + rest) / ok}


def venice(c):
    y = c.bond_yield ** 10
    return (8 * c.die(v5.CPU_CM2, c.n2) + 2 * c.die(3.75, c.n6) + 10 * c.bond_usd + c.venice_pack) / y


def perf(job):
    """(performanta generala fata de Venice, W, debit AI, W la AI) cu n_ai si n_cpu unitati functionale."""
    n_ai, n_cpu, m, ext_only = job
    ch = mem.Chip3D(T, n_ai, n_cpu, m)
    x = cl.best(ch, "cpu", SET_W)
    p = mem.bounded(x[0] * T.speed * cl.TILE / v5.VENICE, mem.GENERAL, 1.0, m, ch.cm2)
    a = cl.best(ch, "ai", SET_W) if n_ai else (0,) * 5
    return p, x[3], a[0], a[3]


def tco(c, price, server, watts):
    return price + server + c.energy(watts)


def compare(c, n, p, w, markup=None):
    """(cost total / performanta VdoC-5, acelasi pentru Venice)."""
    k = markup or c.markup
    return tco(c, k * chip(c, n)["total"], c.server, w) / p, tco(c, c.venice_list, c.venice_server, 600)


def main():
    OUT.mkdir(exist_ok=True)
    c = C5()
    full, nv = v5.tiles(T), v5.tiles(T, 8)
    sizes = (6, 8, 10, 12, 16, 20, 24, 28, full)
    jobs = [(0, n - spares(n), mem.BASE, 0) for n in sizes]
    jobs += [(8, nv - spares(nv + 8), mem.BASE, 0), (8, nv, mem.BASE, 0),
             (0, full - 2, replace(mem.BASE, hit=.6), 0), (0, full - 2, mem.BEST, 0)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = list(pool.map(perf, jobs))
    vk, mk = venice(c), c.venice_list / venice(c)
    print(f"Venice: cost {vk:.0f} $, adaos {mk:.1f}; chiplet A14 {c.die(CPU_CM2, c.a14):.0f} $, cu DRAM {stacked(c, CPU_CM2):.0f} $")

    rows = []
    for n, r in zip(sizes, res):
        k = chip(c, n)
        a, v = compare(c, n, r[0], r[1])
        b, _ = compare(c, n, r[0], r[1], mk)
        rows.append((n, 32 * n, r[0], r[1], k["total"], k["total"] / r[0] / vk, a, 100 * (1 - a / v),
                     100 * (1 - b / v), b, v))
    write_csv("v11_editii.csv", ("chipleturi", "nuclee", "performanta", "putere_w", "cost_usd", "cost_pe_perf_fata_venice",
              "tco_pe_perf_usd", "castig_adaos3_pct", "castig_adaos_venice_pct", "tco_adaos_venice_usd",
              "tco_venice_usd"), rows)
    p, w = res[len(sizes) - 1][:2]
    parts = chip(c, full)
    write_csv("v11_componente.csv", ("componenta", "usd"), list(parts.items()))
    a, v = compare(c, full, p, w)
    b, _ = compare(c, full, p, w, mk)
    eq = lambda x: num(x * p, 0)
    write_tex("v11_cost.tex", [
        ("cost de fabricație (\\$)", num(parts["total"], 0), eq(vk)),
        ("preț, adaos 3 (\\$)", num(3 * parts["total"], 0), eq(c.venice_list)),
        ("server fără memorie (\\$)", num(c.server, 0), eq(c.venice_server)),
        ("energie, 5 ani (\\$)", num(c.energy(w), 0), eq(c.energy(600))),
        ("total, adaos 3 (\\$)", num(a * p, 0), eq(v)),
        ("total, adaosul Venice (\\$)", num(b * p, 0), eq(v))])

    # adaosul la care costul total este egal cu al lui Venice
    even = (v * p - c.server - c.energy(w)) / parts["total"]
    save = (v - a) * p
    write_csv("v11_prag.csv", ("adaos_venice", "adaos_egalitate", "economie_pe_cip_usd", "marja_pe_cip_usd",
              "cipuri_pentru_proiectare", "castig_fata_de_succesor_pct"),
              [(mk, even, save, 2 * parts["total"], c.nre / (2 * parts["total"]),
                100 * (1 - a * v5.SUCCESSOR / v))])

    r = res[len(sizes)]
    vc = chip(c, nv, 8)["total"]
    tv = tco(c, c.markup * vc, c.server, (r[1] + r[3]) / 2)
    duty = (1 + c.idle) / 2
    sep = tco(c, c.h100 + r[0] * c.venice_list, (1 + r[0]) * c.venice_server, duty * (700 + 600 * r[0]))
    tvk = tco(c, mk * vc, c.server, (r[1] + r[3]) / 2)
    write_csv("v11_vibrant.csv", ("cost_usd", "clasic_venice", "clasic_toate_chipleturile", "debit_ai", "total_vibrant",
              "total_separat", "raport", "raport_adaos_venice"),
              [(vc, r[0], res[len(sizes) + 1][0], r[2], tv, sep, tv / sep, tvk / sep)])

    low, high = res[len(sizes) + 2], res[len(sizes) + 3]
    sens = [("base", 100 * (1 - a / v))]
    var = [("a14", 60000., 35000.), ("d0", .2, .05), ("dram", 15000., 2500.), ("layer_yield", .95, .995),
           ("bond_yield", .97, .998), ("cooling", 3000., 500.), ("markup", 5., 2.), ("kwh", .10, .30),
           ("venice_list", 9000., 14904.)]
    for name, x, y in var:
        out = []
        for z in (x, y):
            d = replace(c, **{name: z})
            q, u = compare(d, full, p, w)
            out.append(100 * (1 - q / u))
        sens.append((name, *out))
    out = []
    for z in (low, high):
        q, u = compare(c, full, z[0], z[1])
        out.append(100 * (1 - q / u))
    sens.append(("hit", *out))
    bad = replace(c, a14=60000., d0=.2, dram=15000., layer_yield=.95, bond_yield=.97, cooling=3000., venice_list=9000.)
    good = replace(c, a14=35000., d0=.05, dram=2500., layer_yield=.995, bond_yield=.998, cooling=500.)
    q, u = compare(bad, full, low[0], low[1])
    g, h = compare(good, full, high[0], high[1])
    sens.append(("toate", 100 * (1 - q / u), 100 * (1 - g / h)))
    write_csv("v11_sens.csv", ("parametru", "pesimist", "optimist"), [(s + ("",))[:3] for s in sens])
    write_tex("v11_sens.tex", [(r"\texttt{%s}" % s[0].replace("_", r"\_"), num(s[1], 0), num(s[2], 0)) for s in sens[1:]])
    for f in ("editii", "componente", "prag", "vibrant", "sens"):
        print("==", f, "\n" + (OUT / f"v11_{f}.csv").read_text())


if __name__ == "__main__":
    main()
