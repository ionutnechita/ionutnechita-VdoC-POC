"""VdoC-2 si VdoC-3: strategii care schimba calculul si memoria, nu doar reglajele.

Cu toate strategiile oprite, modelul reproduce politica E din model.py
(verificat in test_v2.py). Sursele parametrilor sunt in sections/strategies.tex.
"""
import math
from dataclasses import dataclass, replace

from .model import Params, guard_needed, voltage

BASE_ZONES = 6


@dataclass(frozen=True)
class Strategy:
    name: str = "E"
    pool: bool = False      # sarcina AI se muta liber intre module
    wide: bool = False      # 8 module AI lente in loc de 4 rapide
    gate: bool = False      # intreruperea alimentarii in repaus
    mem3d: bool = False     # memorie stivuita prin lipire hibrida
    cim: bool = False       # calcul analogic in memorie
    adapt: bool = False     # racire dirijata + marja adaptiva (VdoC-1)
    lowv: bool = False      # tensiune aproape de prag, f minim 0.2
    uncore: bool = False    # oprirea memoriei si a retelei inactive
    tiles: int = 0          # numar explicit de module AI; 0 = dupa `wide`
    zks: int = 1            # chipleturi ZK
    order: str = "a|z|c"    # ordinea limitarii; "az|c" = AI si ZK impreuna

    @property
    def m(self):
        return self.tiles or (8 if self.wide else 4)


FULL = Strategy("VdoC-2", True, True, True, True, True, True)
V3 = replace(FULL, name="VdoC-3", lowv=True, uncore=True)
STEPS = (
    Strategy(),
    Strategy("+mutare", True),
    Strategy("+8 module", True, True),
    Strategy("+oprire", True, True, True),
    Strategy("+memorie 3D", True, True, True, True),
    Strategy("+analogic", True, True, True, True, True),
    FULL,
    replace(FULL, name="+aproape de prag", lowv=True),
    V3,
)
FLAGS = ("wide", "gate", "mem3d", "cim", "adapt", "lowv", "uncore")


@dataclass(frozen=True)
class V2Params:
    gate_eff: float = 0.7       # fractie din scurgerile de repaus eliminata
    gate_idle: float = 0.03     # activitate reziduala cu alimentarea oprita
    gate_cost: float = 0.033    # putere dinamica suplimentara (ipoteza)
    wake_s: float = 0.001       # timp pierdut la pornirea unui modul
    near_hit: float = 0.6       # trafic servit de memoria stivuita
    near_cost: float = 0.2      # energie relativa a unui acces apropiat
    near_static_w: float = 8.0
    cim_share: float = 0.5      # operatii AI executate analogic
    cim_cost: float = 0.5       # energie relativa a unei operatii analogice
    cim_static_w: float = 6.0   # convertoare si periferice
    low_f: float = 0.2
    low_guard: float = 0.010    # V, variatii mai mari aproape de prag
    uncore_eff: float = 0.5     # fractie eliminata din 45 W la trafic zero
    t_target: float = 50.0      # ales din analiza VdoC-1


class Chip:
    """Configuratia si functiile de putere ale unui cip."""

    def __init__(self, s, profile, p=Params(), q=V2Params(), tiles=None):
        self.s, self.pr, self.p, self.q = s, profile, p, q
        self.fmin = q.low_f if s.lowv else p.f_min
        self.m = tiles or s.m
        self.n = self.m + 1 + s.zks
        self.cpu, self.zk = self.m, range(self.m + 1, self.n)
        self.dyn = [p.dyn_w[0]] * self.m + [p.dyn_w[4]] + [p.dyn_w[5]] * s.zks
        self.leak = [p.leak_w[0]] * self.m + [p.leak_w[4]] + [p.leak_w[5]] * s.zks
        if s.cim:
            k = 1 - q.cim_share + q.cim_share * q.cim_cost
            self.dyn[:self.m] = [d * k for d in self.dyn[:self.m]]
        if s.gate:
            self.dyn = [d * (1 + q.gate_cost) for d in self.dyn]
        self.coolant = profile.ambient_c + 5.0
        self.flow0 = p.flow_fixed * BASE_ZONES / self.n   # acelasi debit total

    def zone(self, i, f, busy, temp, guard):
        p, q, s = self.p, self.q, self.s
        v = voltage(p, max(f, self.fmin), guard) / 0.85
        if f < p.f_min and s.lowv:
            v += q.low_guard / 0.85
        idle = q.gate_idle if s.gate else p.idle_activity
        act = idle + (1.0 - idle) * busy
        on = 1.0 - q.gate_eff * (1.0 - busy) if s.gate else 1.0
        leak = self.leak[i] * v * on * math.exp((temp - 85.0) / p.leak_theta)
        return self.dyn[i] * act * v * v * f + leak

    def guard(self, temp):
        if not self.s.adapt:
            return self.p.guard_static
        return min(self.p.guard_static,
                   guard_needed(temp, self.pr.age) + self.p.guard_safety)

    def overhead(self, flow):
        p, q, s = self.p, self.q, self.s
        w = p.quantum_w + p.pump_max_w * (sum(flow) / BASE_ZONES) ** 3
        w += p.valve_w + p.mol_w if s.adapt else 0.0
        w += q.near_static_w if s.mem3d else 0.0
        w += q.cim_static_w if s.cim else 0.0
        return w

    def total(self, freq, busy, temp, guard, over):
        q = self.q
        zp = [self.zone(i, freq[i], busy[i], temp[i], guard[i])
              for i in range(self.n)]
        # trafic raportat la cipul de referinta: aceeasi munca, acelasi trafic
        traffic = sum(b * f for b, f in zip(busy, freq)) / BASE_ZONES
        near = 1 - q.near_hit + q.near_hit * q.near_cost if self.s.mem3d else 1
        static = 55.0
        if self.s.uncore:
            static -= 45 * q.uncore_eff * max(0.0, 1.0 - traffic)
        uncore = static + (70 * near + 65) * traffic
        return (sum(zp) + uncore + over) * (1 + self.p.loss), zp

    def new_flow(self, zp):
        p, room = self.p, max(5.0, self.q.t_target - self.coolant)
        want = [min(1.6, max(0.1, max(0.0, (w / room - p.g_base) / p.g_flow)
                             ** 1.25)) for w in zp]
        k = min(1.0, BASE_ZONES / sum(want))
        return [w * k for w in want]


def limit(chip, freq, cost, cap):
    """Reduce frecventele in ordinea din strategie, pana sub plafon."""
    zones = {"a": range(chip.m), "z": chip.zk, "c": (chip.cpu,)}
    fmin = chip.fmin
    if cost(freq) <= cap:
        return freq
    for names in chip.s.order.split("|"):
        group = [i for x in names for i in zones[x]]
        lo, hi, full = 0.0, 1.0, freq[:]

        def scaled(x):
            out = full[:]
            for i in group:
                out[i] = fmin + (max(full[i], fmin) - fmin) * x
            return out
        for _ in range(10):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if cost(scaled(mid)) > cap else (mid, hi)
        freq = scaled(lo)
        if cost(freq) <= cap:
            return freq
    lo, hi = 0.02, 1.0
    for _ in range(12):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if cost([f * mid for f in freq]) > cap else (mid, hi)
    return [f * lo for f in freq]


def simulate(s, profile, trace, dt, p=Params(), q=V2Params(), log=None):
    """`log`, daca este o lista, primeste restanta ZK dupa fiecare pas."""
    c = Chip(s, profile, p, q)
    if s.zks != 1 and not s.pool:
        raise ValueError("mai multe chipleturi ZK cer mutarea sarcinii")
    n, m = c.n, c.m
    temp = [c.coolant + 15.0] * n
    flow = [c.flow0] * n
    guard = [p.guard_static] * n
    queues = 3 if s.pool else n                # o singura coada AI daca se muta
    backlog = [0.0] * queues
    active = list(range(m))
    boost_s, over_s = 60.0, 10.0
    energy = work = delay = peak = tmax = 0.0
    a_mol, a_valve = dt / p.mol_tau, min(1.0, dt / p.valve_tau)

    for step, d in enumerate(trace):
        woken = ()
        if s.adapt:
            guard = [g + (c.guard(t) - g) * a_mol for g, t in zip(guard, temp)]
        over = c.overhead(flow)
        need = [0.0] * n                       # lucru cerut in acest pas / dt
        freq = [c.fmin] * n
        if s.pool:
            jobs = [sum(d[:4]), d[4], d[5]]
            if step % 10 == 0:                 # la 50 ms: cate module merita
                ask = 1.25 * jobs[0] + 4.0 * backlog[0]
                mean_t = sum(temp[:m]) / m
                best = None
                for k in range(1, m + 1):
                    f = max(c.fmin, ask / k)
                    if f > 1.0 and k < m:
                        continue
                    f = min(1.0, f)
                    busy = min(1.0, jobs[0] / (k * f))
                    w = (k * c.zone(0, f, busy, mean_t, guard[0])
                         + (m - k) * c.zone(0, c.fmin, 0.0, mean_t, guard[0]))
                    if best is None or w < best[0]:
                        best = (w, k)
                if best[1] != len(active) or step % 200 == 0:
                    new = sorted(range(m), key=lambda i: temp[i])[:best[1]]
                    woken = set(new) - set(active) if s.gate else ()
                    active = new
            for i in active:
                freq[i] = min(1.0, max(c.fmin, (1.25 * jobs[0] + 4.0 * backlog[0])
                                       / len(active)))
                need[i] = (jobs[0] + backlog[0] / dt) / len(active)
            for i, group in ((1, (c.cpu,)), (2, c.zk)):
                k = len(group)
                for z in group:
                    freq[z] = min(1.0, max(c.fmin, (1.25 * jobs[i] + 4.0 * backlog[i]) / k))
                    need[z] = (jobs[i] + backlog[i] / dt) / k
        else:
            jobs = [d[i] / m * 4 if m != 4 and i < 4 else d[i] for i in range(4)]
            jobs = [jobs[i % 4] for i in range(m)] + [d[4], d[5]]
            for i in range(n):
                freq[i] = min(1.0, max(c.fmin, 1.25 * jobs[i] + 4.0 * backlog[i]))
                need[i] = jobs[i] + backlog[i] / dt
        for i in range(n):
            if temp[i] > p.t_max - 5.0:
                freq[i] = max(c.fmin, freq[i] * (p.t_max - temp[i]) / 5.0)

        def busy_of(fr):
            return [min(1.0, x / f) for x, f in zip(need, fr)]

        def cost(fr):
            return c.total(fr, busy_of(fr), temp, guard, over)[0]

        cap = (profile.cap_w if over_s > 0 else
               profile.boost_w if boost_s > 0 else profile.nominal_w)
        freq = limit(c, freq, cost, cap)
        watts, zp = c.total(freq, busy_of(freq), temp, guard, over)
        over_s = max(0.0, over_s - dt) if watts > profile.boost_w else (
            min(10.0, over_s + dt / 6))
        boost_s = max(0.0, boost_s - dt) if watts > profile.nominal_w else (
            min(60.0, boost_s + dt / 2))

        if s.pool:
            ai = sum(freq[i] * (dt - q.wake_s if i in woken else dt) for i in active)
            room = [ai, freq[c.cpu] * dt, sum(freq[z] for z in c.zk) * dt]
        else:
            room = [f * dt for f in freq]
        for j in range(queues):
            done = min(jobs[j] * dt + backlog[j], room[j])
            backlog[j] += jobs[j] * dt - done
            work += done
            delay += backlog[j] * dt

        if log is not None:
            log.append(backlog[-1])
        if s.adapt:
            flow = [x + (y - x) * a_valve for x, y in zip(flow, c.new_flow(zp))]
        old = temp
        temp = [old[i] + dt / p.heat_cap * (
            zp[i] - (p.g_base + p.g_flow * flow[i] ** 0.8) * (old[i] - c.coolant)
            + p.g_side * (old[i - 1] + old[(i + 1) % n] - 2 * old[i]))
            for i in range(n)]
        energy += watts * dt
        peak = max(peak, watts)
        tmax = max(tmax, max(temp))
    return {"energy_j": energy, "work": work, "j_per_work": energy / work,
            "delay_ms": 1000 * delay / work, "left": sum(backlog),
            "peak_w": peak, "tmax_c": tmax, "seconds": len(trace) * dt}


def _sustained(s, profile, p=Params(), q=V2Params(), alive=None, side_load=0.3,
               zk_load=None):
    """Regim stabil cu exact `alive` module AI pornite; None daca nu incape."""
    c = Chip(s, profile, p, q)
    alive = c.m if alive is None else alive
    side = [side_load] + [side_load if zk_load is None else zk_load] * s.zks
    if alive == 0:
        return 0.0, 0.0, 0.0, c.coolant, 0.0

    def steady(f):
        freq = [f] * alive + [c.fmin] * (c.m - alive) + [max(c.fmin, x) for x in side]
        busy = [1.0] * alive + [0.0] * (c.m - alive) + [
            x / max(c.fmin, x) for x in side]
        temp, flow = [60.0] * c.n, [c.flow0] * c.n
        for _ in range(60):
            guard = [c.guard(t) for t in temp]
            watts, zp = c.total(freq, busy, temp, guard, c.overhead(flow))
            if s.adapt:
                flow = [(a + b) / 2 for a, b in zip(flow, c.new_flow(zp))]
            temp = [min(150.0, (t + c.coolant + w / (p.g_base + p.g_flow * x ** 0.8)) / 2)
                    for t, w, x in zip(temp, zp, flow)]
        return watts, max(temp), voltage(p, f, guard[0])
    lo, hi = c.fmin, 1.0
    if steady(lo)[0] > profile.cap_w or steady(lo)[1] > p.t_max:
        return None
    if steady(hi)[0] <= profile.cap_w and steady(hi)[1] <= p.t_max:
        lo = hi
    else:
        for _ in range(14):
            mid = (lo + hi) / 2
            w, t, _v = steady(mid)
            lo, hi = (mid, hi) if w <= profile.cap_w and t <= p.t_max else (lo, mid)
    w, t, v = steady(lo)
    return alive * lo, lo, v, t, w


def sustained(s, profile, p=Params(), q=V2Params(), alive=None, zk_load=None):
    """Debitul AI maxim in regim stabil sub plafon.

    Alege si cate dintre modulele functionale raman pornite. Intoarce
    (debit, frecventa, tensiune, temperatura maxima, putere totala).
    """
    alive = Chip(s, profile, p, q).m if alive is None else alive
    options = [_sustained(s, profile, p, q, k, zk_load=zk_load) for k in range(alive + 1)]
    return max((x for x in options if x), default=(0.0,) * 5)


def without(flag):
    return replace(V3, name=f"fara {flag}", **{flag: False})
