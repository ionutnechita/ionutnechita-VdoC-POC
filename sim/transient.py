"""Raspunsul limitatorului de putere la salturi de sarcina (pas de 1 us)."""
import random
from collections import deque

CAP_W = 800.0
WINDOW_US = 10
MODES = ("fara", "software", "reactiv", "reactiv+rampa")


def run(mode, seed=0, steps_us=20000, virus_w=1050.0, setpoint=740.0,
        delay_us=2, ramp_w=20.0, trace=0, exempt_w=0.0):
    """Puterea ceruta sare aleator intre repaus si un varf de virus_w.

    `exempt_w` este consumul constant al decodorului, pe care limitatorul il
    masoara, dar nu il reduce; varful ramane virus_w in total.
    """
    rng = random.Random(seed)
    want, left = 150.0, 200
    power, limit = 150.0, float("inf")
    sensed = deque([power] * (delay_us + 1), maxlen=delay_us + 1)
    window = deque([power] * WINDOW_US, maxlen=WINDOW_US)
    peak_inst = peak_win = lost = asked = 0.0
    bad = 0
    rows = []
    for t in range(steps_us):
        if left == 0:
            want = rng.choice((150.0, 500.0, virus_w))
            left = rng.randint(100, 1500)
        left -= 1
        seen = sensed[0]
        if mode == "software":
            if t % 1000 == 0:
                limit = setpoint if power > setpoint else float("inf")
        elif mode != "fara":
            # reducere proportionala imediata, revenire lenta
            if seen > setpoint:
                limit = exempt_w + (min(limit, power) - exempt_w) * (
                    setpoint - exempt_w) / (seen - exempt_w)
            else:
                limit = min(virus_w, limit + 2.0)
        target = min(want, limit)
        if mode == "reactiv+rampa":
            target = min(target, power + ramp_w)
        power = target
        sensed.append(power)
        window.append(power)
        avg = sum(window) / WINDOW_US
        bad += avg > CAP_W
        peak_inst, peak_win = max(peak_inst, power), max(peak_win, avg)
        asked += min(want, setpoint)
        lost += max(0.0, min(want, setpoint) - power)
        if t < trace:
            rows.append((t, want, power, avg))
    return {"peak_inst": peak_inst, "peak_win": peak_win, "bad": bad,
            "lost_pct": 100 * lost / asked, "rows": rows}
