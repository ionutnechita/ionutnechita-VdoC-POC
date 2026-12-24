"""Calcul clasic (H11) -> results/v8_*    (python3 -m sim.classic)

Performanta este SPECrate2017_int_base raportat la un Xeon 6767P (668, 350 W).
"""
from dataclasses import replace

from . import v2
from .run import OUT, num, write_csv, write_tex
from .run_v6 import DC, P4, SET_W

XEON, XEON_W = 668.0, 350.0
TURIN, VENICE = 3190.0 / 2, 5470.0 / 2             # EPYC 9965 si 9996, rezultate SPEC oficiale
TILE = VENICE / 8 / XEON                           # un chiplet de 32 de nuclee
CPU_SCALE = 0.867                                  # recalibrat: 8 chipleturi = 600 W, fara pierderi
CPU_DYN, CPU_LEAK = 50.0 * CPU_SCALE, 12.0 * CPU_SCALE
MAX_TILES = 24                                     # 36 cm2 pe un disc de 38 cm2
# Google, ISCA 2023: calcul specific + taxe de centru de date, din ciclurile CPU
COVER = (0.58, 0.68)
ACCEL, ACCEL_W = 20.0, 0.10


class Mixed(v2.Chip):
    """n_ai module AI si n_cpu chipleturi CPU dense; zonele CPU si ZK vechi lipsesc."""

    def __init__(self, n_ai, n_cpu, p=P4):
        s = replace(v2.V3, name="mixt", tiles=n_ai + n_cpu)
        super().__init__(s, DC, p)
        k = 1 + self.q.gate_cost
        self.n_ai = n_ai
        self.dyn = self.dyn[:n_ai] + [CPU_DYN * k] * n_cpu + [0.0, 0.0]
        self.leak = self.leak[:n_ai] + [CPU_LEAK] * n_cpu + [0.0, 0.0]

    def steady(self, f_ai, f_cpu, on_ai, on_cpu):
        """(putere, temperatura maxima) cu on_* unitati pornite, restul oprite."""
        p, n_cpu = self.p, self.m - self.n_ai
        run = [f_ai] * on_ai + [0] * (self.n_ai - on_ai) + [f_cpu] * on_cpu + [0] * (
            n_cpu - on_cpu) + [0, 0]
        freq = [max(self.fmin, f) for f in run]
        busy = [float(f > 0) for f in run]
        temp, flow = [60.0] * self.n, [self.flow0] * self.n
        for _ in range(60):
            guard = [self.guard(t) for t in temp]
            w, zp = self.total(freq, busy, temp, guard, self.overhead(flow))
            flow = [(a + b) / 2 for a, b in zip(flow, self.new_flow(zp))]
            temp = [min(150.0, (t + self.coolant + x / (p.g_base + p.g_flow * y ** .8)) / 2)
                    for t, x, y in zip(temp, zp, flow)]
        return w, max(temp)


def best(chip, kind, cap):
    """Debitul maxim al unei singure sarcini sub plafon: (debit, f, pornite, W, C)."""
    count = chip.n_ai if kind == "ai" else chip.m - chip.n_ai
    out = (0.0, 0.0, 0, 0.0, 0.0)

    def at(f, k):
        return chip.steady(f, 0, k, 0) if kind == "ai" else chip.steady(0, f, 0, k)

    def fits(f, k):
        w, t = at(f, k)
        return w <= cap and t <= chip.p.t_max
    for k in range(1, count + 1):
        if not fits(chip.fmin, k):
            continue
        lo, hi = chip.fmin, 1.0
        if fits(hi, k):
            lo = hi
        for _ in range(12):
            if lo == hi:
                break
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fits(mid, k) else (lo, mid)
        out = max(out, (k * lo, lo, k, *at(lo, k)))
    return out


def amdahl(cover, gain):
    return 1 / (1 - cover + cover / gain)


def power_for(target, tiles):
    """Puterea ceruta de `tiles` chipleturi pentru `target` ori un Xeon; None daca f > 1."""
    f = target / (tiles * TILE)
    if f > 1:
        return None
    return Mixed(0, tiles).steady(0, max(.2, f), 0, tiles)


def main():
    OUT.mkdir(exist_ok=True)
    check = Mixed(0, 8).steady(0, 1.0, 0, 8)[0] / (1 + P4.loss)
    print(f"calibrare: 8 chipleturi la f=1: {check:.0f} W (Venice: 600 W); un chiplet = {TILE:.3f} Xeon")
    assert abs(check / 600 - 1) <= 0.01, "calibrare respinsa"

    rows = []
    for n in (1, 2, 4, 6, 9, 12, 16, 20, MAX_TILES):
        x = best(Mixed(0, n), "cpu", SET_W)
        rows.append((n, 32 * n, x[0] * TILE, x[1], x[2], x[3], x[4]))
    write_csv("v8_limita.csv", ("chipleturi", "nuclee", "fata_de_xeon", "frecventa",
              "pornite", "putere_w", "tmax_c"), rows)
    by = {r[0]: r for r in rows}
    clasic, own, limit = by[9][2], by[1][2], by[MAX_TILES][2]

    accel = best(Mixed(0, 9), "cpu", SET_W * (1 - ACCEL_W))[0] * TILE
    accel_l = best(Mixed(0, MAX_TILES), "cpu", SET_W * (1 - ACCEL_W))[0] * TILE
    acc = [(c, g, amdahl(c, g), accel * amdahl(c, g), accel_l * amdahl(c, g))
           for c in (.3, *COVER, .8, .9, .95) for g in (ACCEL, 1e9)]
    write_csv("v8_acceleratoare.csv", ("acoperire", "accelerare", "factor", "clasic", "limita_24"), acc)
    write_csv("v8_acoperire.csv", ("acoperire", "clasic", "limita"), [
        (c, accel * amdahl(c / 100, ACCEL), accel_l * amdahl(c / 100, ACCEL)) for c in range(0, 100, 3)])
    need = [(name, 1 - (b / 21)) if g is None else (name, (1 - b / 21) / (1 - 1 / g))
            for name, b, g in (("Clasic", accel, ACCEL), ("limita", accel_l, ACCEL))]

    power = [(n, *(power_for(21, n) or ("", ""))) for n in (24, 42, 48, 64)]
    write_csv("v8_putere21.csv", ("chipleturi", "putere_w", "tmax_c"), power)

    # Universal (8 + 9) este o explorare facuta dupa rezultatul H11d, nu o ipoteza
    hyb, uni, rows = Mixed(4, 5), Mixed(8, 9), []
    for name, chip, kind, unit in (("Hibrid", hyb, "ai", 1.0), ("Hibrid", hyb, "cpu", TILE),
                                   ("Universal", uni, "ai", 1.0), ("Universal", uni, "cpu", TILE)):
        full = best(chip, kind, SET_W)
        # impartire fixa: consumul comun, plus jumatate din puterea ramasa
        base = chip.steady(0, 0, 0, 0)[0]
        half = best(chip, kind, base + (SET_W - base) / 2)
        rows.append((name, kind, half[0] * unit, full[0] * unit, 100 * (full[0] / half[0] - 1),
                     half[1], full[1], half[3], full[3]))
    write_csv("v8_hibrid.csv", ("editie", "sarcina", "fix", "adaptiv", "castig_pct", "f_fix",
              "f_adaptiv", "w_fix", "w_adaptiv"), rows)

    edit = []
    for name, chip in (("Max", None), ("Hibrid", hyb), ("Clasic", Mixed(0, 9)), ("Universal", uni),
                       ("limita", Mixed(0, MAX_TILES))):
        if chip is None:
            ai, cpu, cores = v2.sustained(v2.V3, replace(DC, nominal_w=SET_W, boost_w=SET_W,
                                          cap_w=SET_W), P4)[0], own, 32
        else:
            ai = best(chip, "ai", SET_W)[0] if chip.n_ai else 0.0
            cpu, cores = best(chip, "cpu", SET_W)[0] * TILE, 32 * (chip.m - chip.n_ai)
        edit.append((name, cores, ai, cpu, cpu / own))
    write_csv("v8_editii.csv", ("editie", "nuclee", "debit_ai", "clasic_vs_xeon",
              "clasic_vs_max"), edit)
    names = {"limita": "limita discului"}
    write_tex("v8_editii.tex", [(names.get(a, a), str(b), num(150 * (4 if a == "Hibrid" else 8 if a in ("Max", "Universal") else 0) / 100 + 1.55 * b / 32, 0),
                                 num(c, 1), num(d), num(e))
                                for a, b, c, d, e in edit])
    print(f"H11a {clasic:.2f}  H11b {clasic / own:.2f}  H11c {accel * amdahl(COVER[0], ACCEL):.1f}"
          f"-{accel * amdahl(COVER[1], ACCEL):.1f}  H11d {sum(r[4] for r in rows[:2]) / 2:.1f}%  "
          f"limita {limit:.2f}  acoperire necesara {need}")
    for f in ("limita", "editii", "acceleratoare", "putere21", "hibrid"):
        print("==", f, "\n" + (OUT / f"v8_{f}.csv").read_text())


if __name__ == "__main__":
    main()
