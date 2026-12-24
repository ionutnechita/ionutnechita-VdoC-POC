"""Ruleaza experimentele si scrie CSV-urile si tabelele LaTeX.

    python3 -m sim.run          # toate experimentele -> results/
    python3 -m sim.run demo     # exemplu scurt in terminal
"""
import csv
import math
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import transient
from .model import (Params, POLICIES, PROFILES, WORKLOADS,
                    make_workload, scaled, simulate)

OUT = Path(__file__).resolve().parent.parent / "results"
DT, SECONDS, SEEDS = 0.005, 120.0, range(5)
BY_NAME = {p.name: p for p in POLICIES}
SENS = ("leak_w", "dyn_w", "guard_static", "guard_safety", "mol_w",
        "g_flow", "pump_max_w", "loss")


def job(args):
    policy, profile, kind, seed, factors, record = args
    trace = make_workload(kind, SECONDS, DT, seed)
    return simulate(BY_NAME[policy], PROFILES[profile], trace, DT,
                    scaled(Params(), **dict(factors)), seed, record)


def ci95(xs):
    return 2.776 * st.stdev(xs) / math.sqrt(len(xs))     # t, 4 grade de lib.


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


WORDS = {"mixt": "mixed", "suprasarcina": "overload", "Fix": "Fixed",
         "E+Mec": "E+Mech", "ideal": "ideal", "fara": "none",
         "reactiv": "reactive", "reactiv+rampa": "reactive+ramp",
         "software": "software", "+mutare": "+pooling", "+8 module": "+8 tiles",
         "+oprire": "+gating", "+memorie 3D": "+3D memory",
         "+analogic": "+analog", "+aproape de prag": "+near-threshold",
         "E + rotatie": "E + rotation", "VdoC-3 plin": "VdoC-3 loaded",
         "pesimist": "pessimistic",
         "referință": "reference", "utilizare 1\\%": "1\\% utilization",
         "utilizare 20\\%": "20\\% utilization",
         "5\\,pJ pe operație": "5\\,pJ per operation",
         "50\\,pJ pe operație": "50\\,pJ per operation",
         "umiditate": "humidity", "umiditate + OECT nou": "humidity + new OECT",
         "umiditate + OECT, 16 zile": "humidity + OECT, 16 days",
         "umiditate + OECT, 30 zile": "humidity + OECT, 30 days",
         "OECT nou, singur": "new OECT alone",
         "umiditate + electrod": "humidity + electrode",
         "evaporare lentă (1/10)": "slow evaporation (1/10)",
         "evaporare rapidă (x10)": "fast evaporation (x10)",
         "scurt în 10 s": "short in 10 s", "scurt în 120 s": "short in 120 s",
         "cost de fabricație (\\$)": "manufacturing cost (\\$)",
         "preț de vânzare (\\$)": "selling price (\\$)",
         "energie, 5 ani (\\$)": "energy, 5 years (\\$)",
         "fără dovezi": "no proofs", "ritm 9 s": "paced over 9 s",
         "AI și ZK împreună": "AI and ZK together",
         "siliciu de calcul (cm$^2$)": "compute silicon (cm$^2$)",
         "preț estimat (\\$)": "estimated price (\\$)",
         "debit AI, fără dovezi": "AI throughput, no proofs",
         "debit AI, ZK la maximum": "AI throughput, ZK at maximum",
         "dovezi pe minut, maximum": "proofs per minute, maximum",
         "J pe dovadă, AI oprit": "J per proof, AI off",
         "Hibrid": "Hybrid", "Clasic": "Classic", "limita discului": "disc limit",
         "preț, adaos 3 (\\$)": "price, markup 3 (\\$)",
         "server fără memorie (\\$)": "server without memory (\\$)",
         "total, adaos 3 (\\$)": "total, markup 3 (\\$)",
         "total, adaosul Venice (\\$)": "total, Venice markup (\\$)", r"\texttt{toate}": r"\texttt{all}",
         "nominal": "nominal", "cu decodor": "with decoder",
         "consum +10\\%, zgomot": "power +10\\%, noise",
         "toate active": "all active", "rezervă rece": "cold spare", "rotație": "rotation",
         "Max, fără server": "Max, no server", "Max, cu server": "Max, with server", "VdoC-5 Clasic": "VdoC-5 Classic",
         "memorie externă": "external memory", "externă dublă": "doubled external",
         "memorie 3D": "3D memory", "3D, totul optimist": "3D, all optimistic",
         "9 chipleturi, azi": "9 chiplets, today", "+ disc de 90 mm": "+ 90 mm disc",
         "+ proces A14": "+ A14 process", "+ reconfigurare (VdoC-5)": "+ reconfiguration (VdoC-5)",
         "reconfigurare optimistă": "optimistic reconfiguration",
         "+ comunicație la jumătate": "+ halved communication",
         "module AI": "AI tiles", "putere medie (W)": "mean power (W)",
         "cost total, 5 ani (\\$)": "total cost, 5 years (\\$)",
         "8. Termo-mecanic": "8. Thermo-mechanical",
         "7. Calcul (CPU și AI)": "7. Compute (CPU and AI)", "6. Memorie": "6. Memory",
         "5. Interconectare": "5. Interconnect",
         "4. Încredere și control": "4. Trust and control",
         "3. Interfață cuantică": "3. Quantum interface",
         "1. Bază, I/O": "1. Base, I/O", "Pierderi de conversie": "Conversion losses",
         "Rezerva limitatorului": "Limiter reserve",
         "cost pe debit, 5 ani (\\$)": "cost per throughput, 5 years (\\$)"}
RO = {"fara": "fără", "reactiv+rampa": "reactiv+rampă", "E + rotatie": "E + rotație"}


def write_tex(name, rows):
    """Scrie randurile in romana (results/) si in engleza (results/en/)."""
    (OUT / "en").mkdir(exist_ok=True)
    for path, words in ((OUT, RO), (OUT / "en", WORDS)):
        text = "".join(" & ".join(words.get(c, c) for c in r) + " \\\\\n"
                       for r in rows)
        if path != OUT:
            text = text.replace("{,}", ".")
        (path / name).write_text(text)


def num(x, d=1):
    x = round(x, d) + 0.0        # fara "-0,0"
    return f"{x:.{d}f}".replace(".", "{,}").replace("-", "$-$")


def main():
    OUT.mkdir(exist_ok=True)
    main_keys = [(p.name, "datacenter", w, s, (), 0)
                 for w in WORKLOADS for p in POLICIES for s in SEEDS]
    prof_keys = [(p, prof, "mixt", s, (), 0) for prof in ("auto", "edge")
                 for p in ("E", "VdoC") for s in SEEDS]
    sens_keys = [(p, "datacenter", "mixt", 0, ((k, x),), 0)
                 for k in SENS for x in (0.5, 1.5) for p in ("E", "VdoC")]
    ts_keys = [(p, "datacenter", "suprasarcina", 0, (), 40)
               for p in ("Fix", "E", "VdoC")]
    # Analiza facuta dupa rezultatul principal: tinta termica si limita ideala
    # (straturi fara consum propriu, racire maxima, marja fara rezerva).
    targets = [(f"{t} C", (("t_target", t / 70),)) for t in (45, 50, 55, 60, 70)]
    ideal = (("mol_w", 0), ("valve_w", 0), ("pump_max_w", 0),
             ("t_target", 0.5), ("guard_safety", 0), ("mol_noise", 0))
    variants = targets + [("ideal", ideal)]
    var_keys = [("VdoC", "datacenter", w, s, f, 0) for _, f in variants
                for w in WORKLOADS for s in SEEDS]
    keys = main_keys + prof_keys + sens_keys + ts_keys + var_keys
    with ProcessPoolExecutor(max_workers=4) as pool:
        res = dict(zip(keys, pool.map(job, keys, chunksize=2)))

    def save(a, b, prof, w, seed, fac=()):
        x = res[a, prof, w, seed, fac, 0]["j_per_work"]
        y = res[b, prof, w, seed, fac, 0]["j_per_work"]
        return 100 * (1 - y / x)

    rows, tex = [], []
    for w in WORKLOADS:
        for p in POLICIES:
            rs = [res[p.name, "datacenter", w, s, (), 0] for s in SEEDS]
            sv = [save("E", p.name, "datacenter", w, s) for s in SEEDS]
            row = (w, p.name, st.mean(r["j_per_work"] for r in rs),
                   st.mean(sv), ci95(sv), st.mean(r["delay_ms"] for r in rs),
                   max(r["peak_w"] for r in rs), max(r["tmax_c"] for r in rs),
                   sum(r["margin_errors"] for r in rs),
                   max(r["left"] for r in rs))
            rows.append(row)
            tex.append((w if p.name == "Fix" else "", p.name, num(row[2], 0),
                        "--" if p.name == "E" else
                        f"{num(row[3])} $\\pm$ {num(row[4])}",
                        num(row[5]), num(row[6], 0), num(row[7], 0)))
    write_csv("politici.csv", ("sarcina", "politica", "j_per_lucru",
              "economie_vs_E_pct", "ic95", "intarziere_ms", "varf_w",
              "tmax_c", "erori_marja", "restanta"), rows)
    write_tex("politici.tex", tex)

    rows, tex = [], []
    for prof in ("datacenter", "auto", "edge"):
        sv = [save("E", "VdoC", prof, "mixt", s) for s in SEEDS]
        rs = [res["VdoC", prof, "mixt", s, (), 0] for s in SEEDS]
        row = (prof, PROFILES[prof].cap_w, st.mean(sv), ci95(sv),
               max(r["peak_w"] for r in rs), max(r["tmax_c"] for r in rs))
        rows.append(row)
        tex.append((prof, num(row[1], 0), f"{num(row[2])} $\\pm$ {num(row[3])}",
                    num(row[4], 0), num(row[5], 0)))
    write_csv("profile.csv", ("profil", "plafon_w", "economie_pct", "ic95",
              "varf_w", "tmax_c"), rows)
    write_tex("profile.tex", tex)

    rows = [(k, *(save("E", "VdoC", "datacenter", "mixt", 0, ((k, x),))
                  for x in (0.5, 1.5))) for k in SENS]
    write_csv("sensibilitate.csv", ("parametru", "minus50", "plus50"), rows)
    write_tex("sensibilitate.tex", [
        (r"\texttt{%s}" % k.replace("_", r"\_"), num(a), num(b))
        for k, a, b in rows])

    rows, tex = [], []
    for name, fac in variants:
        sv = [st.mean(100 * (1 - res["VdoC", "datacenter", w, s, fac, 0]["j_per_work"]
                             / res["E", "datacenter", w, s, (), 0]["j_per_work"])
                      for s in SEEDS) for w in WORKLOADS]
        rows.append((name, *sv))
        tex.append((name.replace(" C", r"\,\textdegree C"), *map(num, sv)))
    write_csv("limita.csv", ("varianta", *WORKLOADS), rows)
    write_tex("limita.tex", tex)

    for p in ("Fix", "E", "VdoC"):
        write_csv(f"timp_{p.lower()}.csv", ("t", "w", "tmax", "debit", "marja"),
                  [[round(x, 4) for x in r] for r in
                   res[p, "datacenter", "suprasarcina", 0, (), 40]["rows"]])

    rows, tex = [], []
    for m in transient.MODES:
        rs = [transient.run(m, s) for s in range(20)]
        row = (m, max(r["peak_inst"] for r in rs),
               max(r["peak_win"] for r in rs), sum(r["bad"] for r in rs),
               st.mean(r["lost_pct"] for r in rs))
        rows.append(row)
        tex.append((m, num(row[1], 0), num(row[2], 0), str(row[3]),
                    num(row[4], 2)))
    write_csv("limitator.csv", ("mod", "varf_instant_w", "varf_10us_w",
              "ferestre_peste_800", "putere_pierduta_pct"), rows)
    write_tex("limitator.tex", tex)
    for f in ("politici", "profile", "sensibilitate", "limita", "limitator"):
        print(f"\n== {f}")
        print((OUT / f"{f}.csv").read_text())


def demo():
    print("Suprasarcina, 60 s, profil datacenter (plafon 800 W)\n")
    trace = make_workload("suprasarcina", 60.0, DT, 0)
    for p in POLICIES:
        r = simulate(p, PROFILES["datacenter"], trace, DT, record=400)
        bars = "".join(" .:-=+*#%@"[min(9, int(x[1] / 80))] for x in r["rows"])
        print(f"{p.name:6} |{bars}| {r['j_per_work']:6.1f} J/lucru  "
              f"varf {r['peak_w']:4.0f} W  Tmax {r['tmax_c']:3.0f} C")


if __name__ == "__main__":
    demo() if sys.argv[1:] == ["demo"] else main()
