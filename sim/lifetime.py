"""Longevitate: imbatranire (BTI) si defecte (electromigrare) pe 15 ani.

Rezultatele sunt relative: durata de viata este calibrata pe cel mai solicitat
modul AI al cipului de referinta E, in aceeasi misiune.
"""
import math
import random
import statistics as st

from .model import PROFILES, Params, voltage
from .v2 import V3, Chip, Strategy, sustained

KB = 8.617e-5
DEMAND = 2.0                       # cerere AI medie, 50% din capacitatea lui E
CONFIGS = {                        # nume: (strategie, rotatie, cerere AI)
    "E": (Strategy(), False, DEMAND),
    "E + rotatie": (Strategy("p", pool=True), True, DEMAND),
    "VdoC-3": (V3, True, DEMAND),
    # aceeasi incarcare relativa ca E: cipul primeste mai multa munca
    "VdoC-3 plin": (V3, True, 2 * DEMAND),
}
BTI_N, BTI_EA, BTI_GAMMA = 0.2, 0.08, 3.0
BTI_REF_V = 0.025                  # V dupa 10 ani la 85 C, 0.85 V, sarcina plina
EM_N, EM_EA, WEIBULL = 1.1, 0.9, 2.0


def loads(strategy, rotate, alive, chip, demand):
    """[(sarcina cand e activ, fractia de timp activ)] pentru fiecare modul."""
    if rotate or strategy.pool:
        best = None
        for k in range(1, alive + 1):
            x = demand / k
            if x > 1.0 and k < alive:
                continue
            x = min(1.0, x)
            f = min(1.0, max(chip.fmin, 1.25 * x))
            w = (k * chip.zone(0, f, x / f, 60.0, 0.05)
                 + (alive - k) * chip.zone(0, chip.fmin, 0.0, 60.0, 0.05))
            if best is None or w < best[0]:
                best = (w, k, x)
        _, k, x = best
        if rotate:
            return [(x, k / alive)] * alive
        return [(x, 1.0)] * k + [(0.0, 1.0)] * (alive - k)
    share = [0.4, 0.3, 0.2, 0.1][:alive]
    return [(min(1.0, demand * s / sum(share)), 1.0) for s in share]


def stress(strategy, rotate, alive, demand):
    """(temperatura, tensiune, curent relativ, fractie activa) pe modul."""
    p = Params()
    c = Chip(strategy, PROFILES["datacenter"])
    out = []
    flow = c.flow0
    for x, duty in loads(strategy, rotate, alive, c, demand):
        f = min(1.0, max(c.fmin, 1.25 * x))
        t = 50.0
        for _ in range(60):
            w = c.zone(0, f, x / f, t, c.guard(t))
            if strategy.adapt:
                flow = c.new_flow([w] * c.n)[0]
            t = (t + c.coolant + w / (p.g_base + p.g_flow * flow ** 0.8)) / 2
        v = voltage(p, f, c.guard(t))
        out.append((t, v, max(0.02, x * v / 0.85), duty))
    return out


def em_rate(t, v, j, duty):
    return duty * j ** EM_N * math.exp(-EM_EA / KB * (1 / (t + 273.15) - 1 / 358.15))


def bti_k(t, v):
    return (BTI_REF_V / 10 ** BTI_N * (v / 0.85) ** BTI_GAMMA
            * math.exp(-BTI_EA / KB * (1 / (t + 273.15) - 1 / 358.15)))


def run(name, chips=400, years=15, eta=30.0, seed=0, config=None, p=Params(),
        cap=None, cond=None):
    """Intoarce, pe ani: (debit mediu %, cipuri cu debit >= 95 %, debit absolut).

    `cap[k]` (debitul) si `cond[k]` (o stare de uzura egala pentru toate sau o lista,
    cu modulele oprite la sfarsit) pot fi date direct, pentru k unitati functionale; altfel se calculeaza din `config`.
    """
    pr = PROFILES["datacenter"]
    ref = max(em_rate(*z) for z in stress(Strategy(), False, 4, DEMAND))
    if cap is None:
        s, rotate, demand = config or CONFIGS[name]
        m = s.m
        cap = {k: sustained(s, pr, p, alive=k)[0] for k in range(m + 1)}
        cond = {k: stress(s, rotate, k, demand) for k in range(1, m + 1)}
    else:
        m = max(cap)
        cond = {k: z if isinstance(z, list) else [z] * k for k, z in cond.items()}
    rng = random.Random(f"{name}-{seed}")
    dt = 1 / 12
    result = [[] for _ in range(years + 1)]
    for _ in range(chips):
        tiles = [{"life": (-math.log(1 - rng.random())) ** (1 / WEIBULL),
                  "spread": max(0.4, rng.gauss(1.0, 0.2)), "dmg": 0.0, "dv": 0.0}
                 for _ in range(m)]
        for month in range(years * 12 + 1):
            if month % 12 == 0:
                # marja fixa de 50 mV acopera 15 mV de zgomot plus imbatranirea
                slow = [max(0.0, x["dv"] + 0.015 - 0.050) / (0.25 / 0.6)
                        for x, z in zip(tiles, cond[len(tiles)] if tiles else ()) if z[3] > 0]
                now = cap[len(tiles)] * (1 - (st.fmean(slow) if slow else 0.0))
                result[month // 12].append(now)
            if not tiles:
                continue
            for x, z in zip(tiles, cond[len(tiles)]):
                x["dmg"] += dt * em_rate(*z) / ref / eta
                k = bti_k(z[0], z[1]) * x["spread"]
                x["dv"] = k * ((x["dv"] / k) ** (1 / BTI_N) + dt * z[3]) ** BTI_N
            tiles = [x for x in tiles if x["dmg"] < x["life"]]
    new = cap[m]
    return [(100 * st.fmean(r) / new,
             100 * sum(x >= 0.95 * new for x in r) / len(r), st.fmean(r))
            for r in result]
