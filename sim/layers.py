"""Stratul 2 (detectarea scurgerilor) si stratul 3 (bucla cuantic-clasic).

    python3 -m sim.layers     # -> results/v4_*

Masurate in literatura: raspunsul si imbatranirea OECT, raspunsul senzorului de
umiditate, latentele QPU. Geometria, evaporarea si mediul sunt ipoteze.
"""
import math
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

from .run import OUT, num, write_csv, write_tex

DAY, YEAR = 86400.0, 365 * 86400.0


@dataclass(frozen=True)
class Leak:
    gap_cm3: float = 10.0         # aerul din jurul chipleturilor
    exchange_s: float = 600.0     # etans; ventilat = 10 s
    sat_g_m3: float = 23.0        # vapori la saturatie, 25 C
    evap_g_s: float = 1e-6        # evaporare in aer uscat
    crit_ul: float = 5.0          # volum care uneste doua conductoare
    dendrite_s: float = 40.0      # apoi, pana la scurtcircuit
    reach_ul: tuple = (0.5, 8.0)  # volum la care lichidul atinge senzorul
    rate: tuple = (0.1, 100.0)    # uL/min, log-uniform
    margin_s: float = 10.0        # timp pentru oprirea pompei
    rh_tau: float = 8.0
    rh_noise: float = 0.1         # puncte RH
    base_s: float = 3600.0        # linia de baza a detectorului
    oect_noise: float = 0.02      # din semnalul unui senzor nou
    oect_sigma: float = 6.0
    electrode_s: float = 1.0      # electrod rezistiv


# zi: (tau in s, semnal ramas). Sensibilitatea masurata este 0.089 (ziua 0), 0.032
# (ziua 13) si 0.022 (ziua 34), interpolata liniar; tau la 30 de zile este ipoteza.
AGES = {0: (60.0, 1.0), 16: (200.0, 0.34), 30: (350.0, 0.27)}


class Air:
    """Umiditatea mediului: ciclu zilnic, variatie lenta si salturi rare."""

    def __init__(self, rng):
        self.rng, self.t = rng, rng.uniform(0, DAY)
        self.slow, self.jump = rng.gauss(0, 5), 0.0

    def step(self, dt):
        r = self.rng
        self.t += dt
        a = math.exp(-dt / 3600)
        self.slow = self.slow * a + 5 * math.sqrt(1 - a * a) * r.gauss(0, 1)
        self.jump *= math.exp(-dt / 1800)
        if r.random() < 2 * dt / DAY:
            self.jump += r.choice((-1, 1)) * r.uniform(5, 25)
        x = 45 + 5 * math.sin(2 * math.pi * self.t / DAY) + self.slow + self.jump
        return min(95.0, max(5.0, x))


class Humidity:
    """Aerul din pachet, senzorul si diferenta fata de linia de baza."""

    def __init__(self, p, rh):
        self.p, self.gap, self.read, self.base = p, rh, rh, rh

    def step(self, dt, ambient, evap_g=0.0):
        p = self.p
        a = 1 - math.exp(-dt / p.exchange_s)
        self.gap += (ambient - self.gap) * a
        self.gap += 100 * evap_g * dt / (p.gap_cm3 * 1e-6 * p.sat_g_m3)
        self.gap = min(100.0, self.gap)
        self.read += (self.gap - self.read) * (1 - math.exp(-dt / p.rh_tau))
        x = self.read + self.p.rh_noise * self.rng_gauss()
        self.base += (x - self.base) * (1 - math.exp(-dt / p.base_s))
        return x - self.base

    rng_gauss = staticmethod(lambda: 0.0)


def make(p, seed):
    rng = random.Random(seed)
    air = Air(rng)
    h = Humidity(p, air.step(30))
    h.rng_gauss = lambda: rng.gauss(0, 1)
    return rng, air, h


def quiet(job):
    """Maximele zilnice ale semnalului intr-un numar de ani fara scurgeri."""
    p, seed, years = job
    _, air, h = make(p, f"q-{seed}")
    for _ in range(1440):
        h.step(30, air.step(30))
    return [max(h.step(30, air.step(30)) for _ in range(2880))
            for _ in range(round(365 * years))]


def leaks(job):
    """Pentru fiecare scurgere: (timp pana la scurt, alarma RH, contact)."""
    p, seed, count, threshold = job
    out = []
    for i in range(count):
        rng, air, h = make(p, f"l-{seed}-{i}")
        for _ in range(720):
            h.step(30, air.step(30))
        rate = math.exp(rng.uniform(*map(math.log, p.rate))) / 60      # uL/s = mg/s
        reach = rng.uniform(*p.reach_ul)
        vol = t = 0.0
        alarm = contact = short = None
        while t < 4 * 3600:
            t += 1.0
            evap = min(vol / 1000 + rate / 1000, p.evap_g_s * (1 - h.gap / 100))
            vol += rate - 1000 * evap
            if h.step(1.0, air.step(1.0), evap) > threshold and alarm is None:
                alarm = t
            if vol >= reach and contact is None:
                contact = t
            if vol >= p.crit_ul:
                short = t + p.dendrite_s
                break
        if short is None:
            continue                       # se evapora: nu produce scurt
        while alarm is None and t < short:
            t += 1.0
            evap = p.evap_g_s * (1 - h.gap / 100)
            vol += rate
            if h.step(1.0, air.step(1.0), evap) > threshold:
                alarm = t
            if vol >= reach and contact is None:
                contact = t
        if contact is None:
            contact = short + max(0.0, reach - vol) / rate
        out.append((60 * rate, short, alarm or math.inf, contact))
    return out


def oect_delay(p, day):
    """Timpul de la contact la depasirea pragului; infinit daca nu ajunge."""
    tau, gain = AGES[day]
    x = p.oect_sigma * p.oect_noise / gain
    return -tau * math.log(1 - x) if x < 1 else math.inf


def in_time(p, events, use_rh=True, contact_delay=None):
    ok = 0
    for _, short, alarm, contact in events:
        t = alarm if use_rh else math.inf
        if contact_delay is not None:
            t = min(t, contact + contact_delay)
        ok += t <= short - p.margin_s
    return 100 * ok / len(events)


# --- stratul 3 -------------------------------------------------------------
# (pregatire pe iteratie, timp pe masuratoare), s: Karalekas et al. 2020
PLACES = {"cloud": (1.0, 270e-6), "local": (36e-3, 21e-6),
          "VdoC": (36e-3 - 5e-3, 21e-6)}      # cel mult: fara reteaua de 5 ms
CYCLE_US, DECODE_US, NVQ_US, VDOC_US = 1.1, 63.0, 3.96, 1.0    # ultima: ipoteza


def iteration_s(place, shots):
    setup, shot = PLACES[place]
    return setup + shots * shot


def reaction_us(link, decode, d=5):
    """Fereastra de d cicluri, legatura dus-intors si decodarea."""
    return d * CYCLE_US + link + decode


def logical_qubits(watts, pj_bit, d):
    """Cati qubiti logici incap in fluxul de sindrom: d^2 - 1 biti pe ciclu."""
    return watts / (pj_bit * 1e-12) / ((d * d - 1) / (CYCLE_US * 1e-6))


SHOW = {"evap x0.1": "evaporare lentă (1/10)",
        "evap x10": "evaporare rapidă (x10)",
        "scurt 10 s": "scurt în 10 s", "scurt 120 s": "scurt în 120 s"}


def main():
    base = Leak()
    cases = {"etans": base, "ventilat": replace(base, exchange_s=10.0),
             "evap x0.1": replace(base, evap_g_s=1e-7),
             "evap x10": replace(base, evap_g_s=1e-5),
             "scurt 10 s": replace(base, dendrite_s=10.0),
             "scurt 120 s": replace(base, dendrite_s=120.0)}
    rows, tex, sens, dist = [], [], [], None
    with ProcessPoolExecutor(max_workers=4) as pool:
        cal = {}
        for x in {c.exchange_s for c in cases.values()}:
            p = replace(base, exchange_s=x)
            top = sorted((v for r in pool.map(quiet, [(p, s, 5) for s in range(8)])
                          for v in r), reverse=True)
            thr = top[40]                                    # 40 de ani, 1 pe an
            check = [v for r in pool.map(quiet, [(p, 100 + s, 5) for s in range(8)])
                     for v in r]
            cal[x] = thr, sum(v > thr for v in check) / 40
        for name, p in cases.items():
            thr, false = cal[p.exchange_s]
            ev = [e for r in pool.map(leaks, [(p, s, 250, thr) for s in range(8)])
                  for e in r]
            res = [in_time(p, ev)]
            res += [in_time(p, ev, True, oect_delay(p, d)) for d in AGES]
            res += [in_time(p, ev, False, oect_delay(p, 0)),
                    in_time(p, ev, True, p.electrode_s)]
            rows.append((name, len(ev), thr, false, *res))
            if name in ("etans", "ventilat"):
                tex.append(res)
            else:
                sens.append((SHOW[name], *(num(res[i], 0) for i in (0, 1, 5))))
            if name == "etans":
                dist = ev
    write_csv("v4_scurgeri.csv", ("caz", "scurgeri_periculoase", "prag_rh",
              "alarme_false_pe_an", "rh", "rh_oect_0z", "rh_oect_16z", "rh_oect_30z",
              "oect_0z", "rh_electrod"), rows)
    names = ("umiditate", "umiditate + OECT nou", "umiditate + OECT, 16 zile",
             "umiditate + OECT, 30 zile", "OECT nou, singur", "umiditate + electrod")
    write_tex("v4_scurgeri.tex", [(n, num(a), num(b)) for n, a, b in zip(names, *tex)])
    write_tex("v4_scurgeri_sens.tex", sens)
    bands = []
    for lo, hi in ((.1, .3), (.3, 1), (1, 3), (3, 10), (10, 30), (30, 100)):
        ev = [e for e in dist if lo <= e[0] < hi]
        if ev:
            bands.append((math.sqrt(lo * hi), len(ev), in_time(base, ev),
                          in_time(base, ev, True, oect_delay(base, 0)),
                          in_time(base, ev, True, base.electrode_s)))
    write_csv("v4_debit.csv", ("ul_min", "n", "rh", "oect", "electrod"), bands)

    write_csv("v4_iteratie.csv", ("masuratori", *PLACES), [
        (n, *(1000 * iteration_s(k, n) for k in PLACES))
        for n in (round(10 ** (e / 8)) for e in range(8, 41))])
    q = [(d, reaction_us(NVQ_US, d), reaction_us(VDOC_US, d)) for d in (63.0, 20.0, 5.0, 1.0)]
    q = [(*r, 100 * (1 - r[2] / r[1])) for r in q]
    write_csv("v4_reactie.csv", ("decodare_us", "nvqlink_us", "vdoc_us", "castig_pct"), q)
    write_tex("v4_reactie.tex", [(num(a, 0), num(b), num(c), num(g)) for a, b, c, g in q])
    write_csv("v4_qubiti.csv", ("distanta", "qubiti_logici_5W_10pJ"),
              [(d, logical_qubits(5, 10, d)) for d in (5, 15, 25)])
    for f in ("scurgeri", "debit", "reactie", "qubiti"):
        print("==", f, "\n" + (OUT / f"v4_{f}.csv").read_text())
    for n in (100, 1000, 2500, 10000):
        print(n, [round(1000 * iteration_s(k, n), 1) for k in PLACES])
    print("oect", {d: round(oect_delay(base, d), 1) for d in AGES})


if __name__ == "__main__":
    main()
