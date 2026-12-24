"""Urmele Azure de inferenta LLM (2023, CC-BY 4.0) ca sarcina pentru simulator.

    python3 -m sim.traces DIRECTOR     # CSV-urile originale -> data/azure_*.csv

Fisierele din data/ contin, la fiecare 250 ms, tokenii de intrare sositi si
tokenii generati. Generarea este intinsa in timp cu 30 ms pe token (ipoteza).
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
NAMES = ("conv", "code")
BIN, TOKEN_S = 0.25, 0.030


def prepare(source):
    DATA.mkdir(exist_ok=True)
    for name in NAMES:
        with open(Path(source) / f"AzureLLMInferenceTrace_{name}.csv") as f:
            rows = [(datetime.fromisoformat(r["TIMESTAMP"][:26]).timestamp(),
                     int(r["ContextTokens"]), int(r["GeneratedTokens"]))
                    for r in csv.DictReader(f)]
        t0, n = rows[0][0], int((rows[-1][0] - rows[0][0]) / BIN) + 1
        prompt, gen = [0] * n, [0.0] * n
        for t, ctx, out in rows:
            prompt[int((t - t0) / BIN)] += ctx
            for k in range(out):
                b = int((t - t0 + (k + 1) * TOKEN_S) / BIN)
                if b < n:
                    gen[b] += 1
        with open(DATA / f"azure_{name}.csv", "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(("tokeni_intrare", "tokeni_generati"))
            w.writerows(zip(prompt, map(int, gen)))


def load(name, gen_cost):
    """Lucrul pe interval de 250 ms, normalizat la media 1."""
    with open(DATA / f"azure_{name}.csv") as f:
        work = [int(r["tokeni_intrare"]) + gen_cost * int(r["tokeni_generati"])
                for r in csv.DictReader(f)]
    mean = sum(work) / len(work)
    return [w / mean for w in work]


def demand(name, start_s, seconds, dt, load_frac, gen_cost=8.0):
    """Cererea pe zone; `load_frac` = media pe ora, din capacitatea AI a lui E."""
    part = load(name, gen_cost)[round(start_s / BIN):round((start_s + seconds) / BIN)]
    trace = []
    for x in part:
        ai = x * load_frac                     # pe fiecare din cele 4 module
        cpu = min(0.9, 0.10 + 0.25 * ai)       # tokenizare, retea, planificare
        trace.extend([[ai] * 4 + [cpu, 0.0]] * round(BIN / dt))
    return trace


if __name__ == "__main__":
    prepare(sys.argv[1])
