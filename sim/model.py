"""Model de putere, temperatura si adaptare pentru VdoC.

Toti parametrii sunt ipoteze de proiectare, nu masuratori. Politicile
primesc aceeasi sarcina, acelasi mediu si acelasi plafon de putere.
"""
import math
import random
from dataclasses import dataclass, replace

HARD_CAP_W = 800.0            # plafon absolut, nu poate fi ridicat din profil
ZONES = ("AI0", "AI1", "AI2", "AI3", "CPU", "ZK")
AI, CPU, ZK = range(4), 4, 5
N = len(ZONES)


@dataclass(frozen=True)
class Profile:
    """Profil configurat din fabrica."""
    name: str = "datacenter"
    cap_w: float = HARD_CAP_W
    boost_w: float = 650.0
    nominal_w: float = 500.0
    ambient_c: float = 25.0
    age: float = 0.5          # 0 = cip nou, 1 = sfarsitul duratei de viata

    def __post_init__(self):
        if not 0 < self.nominal_w <= self.boost_w <= self.cap_w <= HARD_CAP_W:
            raise ValueError("profil invalid: nominal <= boost <= cap <= 800 W")


PROFILES = {
    "datacenter": Profile(),
    "auto": Profile("auto", 600.0, 500.0, 400.0, 45.0, 0.7),
    "edge": Profile("edge", 300.0, 260.0, 220.0, 35.0, 0.5),
}


@dataclass(frozen=True)
class Params:
    dyn_w: tuple = (75.0, 75.0, 75.0, 75.0, 50.0, 30.0)  # la f=1, V=0.85
    leak_w: tuple = (17.0, 17.0, 17.0, 17.0, 12.0, 5.0)  # la V=0.85, 85 C
    leak_theta: float = 40.0      # C pentru crestere de e ori
    idle_activity: float = 0.08   # activitate reziduala cu clock gating
    f_min: float = 0.4
    f_fixed: float = 0.85
    guard_static: float = 0.050   # V, marja pentru cazul cel mai defavorabil
    guard_safety: float = 0.010   # V, peste necesarul estimat
    heat_cap: float = 15.0        # J/K per zona
    g_base: float = 0.6           # W/K fara debit
    g_flow: float = 1.8           # W/K la debit unitar
    g_side: float = 0.5           # W/K intre zone vecine pe inel
    pump_max_w: float = 14.0
    flow_fixed: float = 0.8
    valve_w: float = 1.0
    valve_tau: float = 0.05       # s
    t_target: float = 70.0
    t_max: float = 95.0
    mol_w: float = 5.0
    mol_tau: float = 20.0         # s
    mol_noise: float = 0.002      # V, abatere standard
    quantum_w: float = 10.0
    loss: float = 0.09            # pierderi de conversie, fractie din sarcina


@dataclass(frozen=True)
class Policy:
    name: str
    electronic: bool = False
    mechanical: bool = False
    molecular: bool = False


POLICIES = (
    Policy("Fix"),
    Policy("E", True),
    Policy("E+Mec", True, True),
    Policy("E+Mol", True, False, True),
    Policy("VdoC", True, True, True),
)
WORKLOADS = ("ai", "zk", "mixt", "suprasarcina")


def voltage(p, f, guard):
    return 0.55 + 0.25 * (f - p.f_min) / (1.0 - p.f_min) + guard


def guard_needed(temp, age):
    """Marja de tensiune necesara; creste cu imbatranirea si temperatura."""
    return 0.015 + 0.010 * age + 0.0002 * max(0.0, temp - 60.0)


def zone_power(p, i, f, busy, temp, guard):
    v = voltage(p, f, guard) / 0.85
    act = p.idle_activity + (1.0 - p.idle_activity) * busy
    leak = p.leak_w[i] * v * math.exp((temp - 85.0) / p.leak_theta)
    return p.dyn_w[i] * act * v * v * f + leak


def make_workload(kind, seconds, dt, seed):
    """Cerere per zona (1 = debitul maxim al zonei), constanta pe 250 ms."""
    rng = random.Random(f"{kind}-{seed}")
    hold = round(0.25 / dt)
    levels = {                      # (repaus, varf, probabilitatea varfului)
        "ai": [(.15, .80, .6), (.15, .80, .5), (.10, .70, .3), (.05, .60, .2),
               (.10, .40, .3), (.0, .10, .1)],
        "zk": [(.05, .30, .2)] * 4 + [(.15, .50, .4), (.40, .85, .7)],
        "mixt": [(.10, .75, .4)] * 4 + [(.15, .60, .4), (.10, .80, .4)],
        "suprasarcina": [(.20, .75, .4)] * 4 + [(.20, .60, .4), (.10, .80, .4)],
    }[kind]
    state = [False] * N
    trace = []
    steps = round(seconds / dt)
    for s in range(0, steps, hold):
        surge = kind == "suprasarcina" and 0.35 < (s * dt % 60.0) / 60.0 < 0.50
        row = []
        for i, (lo, hi, prob) in enumerate(levels):
            if rng.random() < 0.3:
                state[i] = rng.random() < prob
            base = hi if state[i] else lo
            row.append(0.98 if surge else
                       min(0.98, max(0.0, base + rng.uniform(-.05, .05))))
        trace.extend([row] * hold)
    return trace[:steps]


def simulate(policy, profile, trace, dt, params=Params(), seed=0, record=0):
    p = params
    rng = random.Random(f"mol-{seed}")
    coolant = profile.ambient_c + 5.0
    temp = [coolant + 15.0] * N
    backlog = [0.0] * N
    guard = [p.guard_static] * N
    noise = [0.0] * N
    flow = [p.flow_fixed] * N
    boost_s, over_s = 60.0, 10.0         # credit peste nominal / peste boost
    energy = work = delay = 0.0
    peak = tmax = 0.0
    margin_errors = 0
    rows = []
    a_mol = dt / p.mol_tau
    a_valve = min(1.0, dt / p.valve_tau)
    noise_k = p.mol_noise * math.sqrt(2 * dt)     # proces OU cu tau = 1 s

    for step, demand in enumerate(trace):
        if policy.molecular:
            for i in range(N):
                goal = guard_needed(temp[i], profile.age) + p.guard_safety
                guard[i] += (goal - guard[i]) * a_mol
                noise[i] += -noise[i] * dt + noise_k * rng.gauss(0, 1)
        g_eff = [min(p.guard_static, guard[i] + noise[i]) for i in range(N)]
        for i in range(N):
            if g_eff[i] < guard_needed(temp[i], profile.age):
                margin_errors += 1

        # Scara electronica: frecventa ceruta de incarcare si restanta.
        if policy.electronic:
            freq = [min(1.0, max(p.f_min, 1.25 * demand[i] + 4.0 * backlog[i]))
                    for i in range(N)]
        else:
            freq = [p.f_fixed] * N
        for i in range(N):
            if temp[i] > p.t_max - 5.0:
                freq[i] = max(p.f_min, freq[i] * (p.t_max - temp[i]) / 5.0)

        pump = p.pump_max_w * (sum(flow) / N) ** 3
        over = p.quantum_w + pump
        over += p.valve_w if policy.mechanical else 0.0
        over += p.mol_w if policy.molecular else 0.0

        def total(fr):
            busy = [min(1.0, (demand[i] + backlog[i] / dt) / fr[i])
                    for i in range(N)]
            zp = [zone_power(p, i, fr[i], busy[i], temp[i], g_eff[i])
                  for i in range(N)]
            traffic = sum(busy[i] * fr[i] for i in range(N)) / N
            uncore = 30 + 70 * traffic + 15 + 40 * traffic + 10 + 25 * traffic
            return (sum(zp) + uncore + over) * (1 + p.loss), zp, busy

        cap = (profile.cap_w if over_s > 0 else
               profile.boost_w if boost_s > 0 else profile.nominal_w)
        watts, zp, busy = total(freq)
        if watts > cap:                  # ordinea de reducere: AI, ZK, CPU
            for group in (AI, (ZK,), (CPU,)):
                full = [freq[i] for i in group]
                lo, hi = 0.0, 1.0
                for _ in range(9):
                    mid = (lo + hi) / 2
                    for i, f in zip(group, full):
                        freq[i] = p.f_min + (max(f, p.f_min) - p.f_min) * mid
                    if total(freq)[0] > cap:
                        hi = mid
                    else:
                        lo = mid
                for i, f in zip(group, full):
                    freq[i] = p.f_min + (max(f, p.f_min) - p.f_min) * lo
                watts, zp, busy = total(freq)
                if watts <= cap:
                    break
            if watts > cap:              # ultima treapta: omitere de ceas
                lo, hi = 0.02, 1.0
                for _ in range(12):
                    mid = (lo + hi) / 2
                    if total([f * mid for f in freq])[0] > cap:
                        hi = mid
                    else:
                        lo = mid
                freq = [f * lo for f in freq]
                watts, zp, busy = total(freq)

        over_s = max(0.0, over_s - dt) if watts > profile.boost_w else (
            min(10.0, over_s + dt / 6))
        boost_s = max(0.0, boost_s - dt) if watts > profile.nominal_w else (
            min(60.0, boost_s + dt / 2))

        for i in range(N):
            done = min(demand[i] * dt + backlog[i], freq[i] * dt)
            backlog[i] += demand[i] * dt - done
            work += done
            delay += backlog[i] * dt

        # Scara mecanica: debit dirijat spre zonele fierbinti.
        if policy.mechanical:
            for i in range(N):
                need = zp[i] / max(5.0, p.t_target - coolant)
                want = max(0.0, (need - p.g_base) / p.g_flow) ** 1.25
                flow[i] += (min(1.6, max(0.1, want)) - flow[i]) * a_valve
            mean = sum(flow) / N
            if mean > 1.0:
                flow = [x / mean for x in flow]

        old = temp[:]
        for i in range(N):
            g = p.g_base + p.g_flow * flow[i] ** 0.8
            side = p.g_side * (old[i - 1] + old[(i + 1) % N] - 2 * old[i])
            temp[i] += dt / p.heat_cap * (
                zp[i] - g * (old[i] - coolant) + side)

        energy += watts * dt
        peak = max(peak, watts)
        tmax = max(tmax, max(temp))
        if record and step % record == 0:
            rows.append((step * dt, watts, max(temp), sum(flow) / N,
                         1000 * sum(g_eff) / N))

    return {
        "energy_j": energy, "work": work,
        "j_per_work": energy / work,
        "delay_ms": 1000 * delay / work,
        "left": sum(backlog), "peak_w": peak, "tmax_c": tmax,
        "margin_errors": margin_errors, "rows": rows,
    }


def scaled(params, **factors):
    """Copie a parametrilor, fiecare inmultit cu factorul dat."""
    new = {}
    for key, k in factors.items():
        old = getattr(params, key)
        new[key] = tuple(x * k for x in old) if isinstance(old, tuple) else old * k
    return replace(params, **new)
