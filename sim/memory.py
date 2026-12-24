"""Memoria lui VdoC-5 (H13) -> results/v10_*    (python3 -m sim.memory)"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

from . import classic as cl
from . import vdoc5 as v5
from .run import OUT, num, write_csv, write_tex
from .run_v6 import SET_W

BW_GAIN = 1.58                                     # MRDIMM-12800 fata de DDR5-8000, masurat
VENICE_BW = 0.957                                  # TB/s, STREAM masurat pe un procesor
H100_BW, H100_AI = 3.35, 7.4                       # TB/s; debitul AI considerat echivalent


def wait_share(ratio):
    """Fractia de timp dictata de banda, cu MRDIMM, din raportul timpilor MRDIMM/DDR5."""
    m = (1 - ratio) / (1 - 1 / BW_GAIN)
    return m / BW_GAIN / ratio


GENERAL, HEAVY = wait_share(93.9 / 99.4), wait_share(1 - .21)


@dataclass(frozen=True)
class Mem:
    hit: float = 0.85         # accesari servite de DRAM-ul lipit
    cost: float = 0.2         # energia fata de HBM
    local: float = 0.8        # trafic de retea si baza care este trafic de memorie
    layers: int = 4
    gb_mm2: float = 0.24      # Gb/mm2
    fill: float = 0.8
    w_gb: float = 0.03
    r_th: float = 0.2         # K cm2/W, prin straturile DRAM
    bw_gb: float = 34.0       # GB/s pe Gb (SeDRAM), limitat la un strat activ

    def capacity(self, cm2):
        return cm2 * 100 * self.gb_mm2 * self.fill * self.layers / 8

    def bandwidth(self, cm2):
        """TB/s, un singur strat activ."""
        return cm2 * 100 * self.gb_mm2 * self.fill * self.bw_gb / 1000


OLD = None                                         # ierarhia VdoC-4: 60% apropiat, retea neschimbata
BASE = Mem()
BEST = Mem(hit=.95, cost=.17, local=.9)


def area(t, n_ai, n_cpu):
    return n_ai * v5.AI_CM2 / t.density + n_cpu * v5.CPU_CM2 / t.density * t.area


class Chip3D(v5.Chip5):
    def __init__(self, t, n_ai, n_cpu, mem):
        super().__init__(t, n_ai, n_cpu)
        self.mem, self.cm2 = mem, area(t, n_ai, n_cpu)

    def work(self, freq, busy):
        return sum(b * f * (self.t.speed if i >= self.n_ai else 1)
                   for i, (b, f) in enumerate(zip(busy, freq))) / 6

    def uncore(self, work):
        q, m = self.q, self.mem
        static = 55 - 45 * q.uncore_eff * max(0.0, 1 - work)
        if m is OLD:
            return static + (70 * (1 - q.near_hit + q.near_hit * q.near_cost) + 65) * work
        dyn = 70 * (1 - m.hit + m.hit * m.cost) + 65 * (1 - m.local * m.hit)
        return static + dyn * work + m.w_gb * m.capacity(self.cm2)

    def total(self, freq, busy, temp, guard, over):
        zp = [self.zone(i, freq[i], busy[i], temp[i], guard[i]) for i in range(self.n)]
        return (sum(zp) + self.uncore(self.work(freq, busy)) + over) * (1 + self.p.loss), zp

    def dram_temp(self, f, kind, on, r_th):
        """Temperatura celei mai calde zone plus caderea prin straturile DRAM."""
        w, t = self.steady(f, 0, on, 0) if kind == "ai" else self.steady(0, f, 0, on)
        i = 0 if kind == "ai" else self.n_ai
        cm2 = v5.AI_CM2 / self.t.density if kind == "ai" else v5.CPU_CM2 / self.t.density * self.t.area
        return t + r_th * self.zone(i, f, 1.0, t, self.guard(t)) / cm2


def classic(t, mem, cap=SET_W):
    """(fata de Venice fara limita de banda, frecventa, putere, W memorie si retea pe Venice)."""
    n = v5.tiles(t)
    c = Chip3D(t, 0, n, mem)
    x = cl.best(c, "cpu", cap)
    perf = x[0] * t.speed * cl.TILE / v5.VENICE
    return perf, x[1], x[3], c.uncore(x[0] * t.speed / 6) / perf


def bounded(perf, share, ext, mem=OLD, cm2=0.0):
    """Performanta cand timpul de asteptare depinde de banda; ext = banda externa / Venice."""
    slow = 1 / ext
    if mem is not OLD:
        slow = mem.hit * VENICE_BW / mem.bandwidth(cm2) + (1 - mem.hit) / ext
    return 1 / ((1 - share) / perf + share * slow)


def both(job):
    return classic(*job)


def main():
    OUT.mkdir(exist_ok=True)
    base, small = v5.Tech(), v5.SMALL
    n = v5.tiles(base)
    cm2 = area(base, 0, n)
    print(f"asteptare: general {GENERAL:.3f}, limitate de memorie {HEAVY:.3f}; DRAM {BASE.capacity(cm2):.0f} GB, "
          f"{BASE.bandwidth(cm2):.0f} TB/s")
    hits = (.6, .7, .8, .85, .9, .95)
    jobs = [(base, OLD), (base, BASE), (small, BEST), (small, BASE), (base, BEST)]
    jobs += [(t, replace(BASE, hit=h)) for h in hits for t in (base, small)]
    jobs += [(base, replace(BASE, **{k: x})) for k, x in (
        ("cost", .3), ("local", .5), ("local", .95), ("layers", 8), ("w_gb", .1))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs += [(base, m, SET_W * (1 - cl.ACCEL_W)) for m in (OLD, BASE)]
        res = list(pool.map(both, jobs))
    old, new, top, small_base, base_best = res[:5]
    rows, tex = [], []
    for name, r, m, ext in (("memorie externă", old, OLD, 1.0), ("externă dublă", old, OLD, 2.0),
                            ("memorie 3D", new, BASE, 1.0), ("3D, totul optimist", top, BEST, 1.0)):
        g, h = bounded(r[0], GENERAL, ext, m, cm2), bounded(r[0], HEAVY, ext, m, cm2)
        rows.append((name, r[0], g, h, r[1], r[3], 100 * (1 - r[3] / old[3]), r[2]))
        tex.append((name, num(r[0]), num(g), num(h), num(r[3], 0)))
    write_csv("v10_clasic.csv", ("memorie", "fara_limita", "general", "limitate_memorie", "frecventa",
              "w_pe_venice", "economie_pct", "putere_w"), rows)
    write_tex("v10_clasic.tex", tex)
    # explorare adaugata la recitire: aceeasi configuratie la putere continua mai mica
    write_csv("v10_putere.csv", ("putere_w", "general"), [
        (w, bounded(classic(base, BASE, w)[0], GENERAL, 1.0, BASE, cm2)) for w in (500.0, 650.0, SET_W)])
    k = 5
    write_csv("v10_local.csv", ("local_pct", "baza", "optimist", "economie_pct"), [
        (100 * h, bounded(res[k + 2 * i][0], GENERAL, 1, replace(BASE, hit=h), cm2),
         bounded(res[k + 2 * i + 1][0], GENERAL, 1, replace(BASE, hit=h), cm2),
         100 * (1 - res[k + 2 * i][3] / old[3])) for i, h in enumerate(hits)])
    # platformele de date: 10% din putere pentru circuite; aceeasi fractie de asteptare ca la general
    data = []
    for name, d, m in (("externă", res[-2], OLD), ("3D", res[-1], BASE)):
        for c in cl.COVER:
            p = d[0] * cl.amdahl(c, cl.ACCEL)
            data.append((name, c, p, bounded(p, GENERAL, 1, m, cm2)))
    write_csv("v10_date.csv", ("memorie", "acoperire", "fara_limita", "cu_banda"), data)
    names = ("cost 0.3", "local 0.5", "local 0.95", "8 straturi", "0.1 W/GB")
    write_csv("v10_sens.csv", ("varianta", "fara_limita", "economie_pct"), [
        (a, r[0], 100 * (1 - r[3] / old[3])) for a, r in zip(names, res[k + 2 * len(hits):-2])])

    nv = v5.tiles(base, 8)
    vib = Chip3D(base, 8, nv, BASE)
    cla = Chip3D(base, 0, n, BASE)
    ai, cc = cl.best(vib, "ai", SET_W), cl.best(cla, "cpu", SET_W)
    vc = cl.best(vib, "cpu", SET_W)
    write_csv("v10_termic.csv", ("editie", "sarcina", "tmax_c", "dram_c", "dram_pesimist_c", "putere_w"), [
        (e, s, x[4], c.dram_temp(x[1], s, x[2], .2), c.dram_temp(x[1], s, x[2], .6), x[3])
        for e, s, c, x in (("Vibrant", "ai", vib, ai), ("Vibrant", "cpu", vib, vc), ("Clasic", "cpu", cla, cc))])

    # simultan: frecventa comuna maxima sub 740 W; cererea de banda externa fata de ce exista
    rows = []
    for name, mem in (("externa", OLD), ("3D", BASE)):
        c = Chip3D(base, 8, nv, mem)
        lo, hi = c.fmin, 1.0
        for _ in range(12):
            f = (lo + hi) / 2
            lo, hi = (f, hi) if c.steady(f, f, 8, nv)[0] <= SET_W else (lo, f)
        a, p = 8 * lo, nv * lo * base.speed * cl.TILE / v5.VENICE
        miss = 1 if mem is OLD else 1 - mem.hit
        need_ai, need_cpu = miss * H100_BW * a / H100_AI, miss * HEAVY * VENICE_BW * p
        ok = min(1.0, VENICE_BW / (need_ai + need_cpu))
        rows.append((name, lo, a, p, need_ai, need_cpu, 100 * (1 - ok)))
    write_csv("v10_simultan.csv", ("memorie", "frecventa", "debit_ai", "clasic_venice", "cerere_ai_tb",
              "cerere_cpu_tb", "pierdere_pct"), rows)
    write_csv("v10_ai.csv", ("debit_ai", "cerere_tb", "externa_tb", "ramas_pct"), [
        (ai[0], H100_BW * ai[0] / H100_AI, VENICE_BW, 100 * VENICE_BW / (H100_BW * ai[0] / H100_AI))])
    for f in ("clasic", "date", "local", "sens", "termic", "simultan", "ai"):
        print("==", f, "\n" + (OUT / f"v10_{f}.csv").read_text())


if __name__ == "__main__":
    main()
