"""Experimentele H2-H4 -> results/v2_*.csv    (python3 -m sim.run_v2)"""
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from . import lifetime, v2
from .model import PROFILES, WORKLOADS, Params, make_workload
from .run import OUT, ci95, num, write_csv, write_tex

DT, SECONDS, SEEDS = 0.005, 60.0, range(100, 105)
Q = v2.V2Params()
SENS = {                     # variante pesimiste / optimiste ale ipotezelor
    "cim_cost": (1.0, 0.25), "cim_share": (0.25, 0.75),
    "near_cost": (0.4, 0.1), "near_hit": (0.3, 0.8),
    "gate_eff": (0.35, 0.95), "gate_cost": (0.066, 0.0),
    "uncore_eff": (0.25, 0.7), "low_f": (0.4, 0.2),
}
WORST = replace(Q, **{k: a for k, (a, _) in SENS.items()})


def energy(job):
    s, prof, kind, seed, q = job
    return v2.simulate(s, PROFILES[prof], make_workload(kind, SECONDS, DT, seed),
                       DT, Params(), q)


def life(job):
    return lifetime.run(*job)


def main():
    OUT.mkdir(exist_ok=True)
    dc, ref = "datacenter", v2.Strategy()
    jobs = [(s, dc, w, i, Q) for s in v2.STEPS for w in WORKLOADS for i in SEEDS]
    jobs += [(v2.without(f), dc, w, i, Q) for f in v2.FLAGS
             for w in ("ai", "mixt") for i in SEEDS[:2]]
    jobs += [(s, p, "mixt", i, Q) for p in ("auto", "edge")
             for s in (ref, v2.V3) for i in SEEDS]
    qs = [(k, side, replace(Q, **{k: x})) for k, pair in SENS.items()
          for side, x in enumerate(pair)]
    jobs += [(v2.V3, dc, "mixt", SEEDS[0], q) for _, _, q in qs]
    jobs += [(v2.V3, dc, w, i, WORST) for w in ("ai", "mixt") for i in SEEDS]
    life_jobs = [(c, 400, 15, eta) for c in lifetime.CONFIGS for eta in (15., 30.)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        lf = pool.map(life, life_jobs)
        res = dict(zip(jobs, pool.map(energy, jobs, chunksize=2)))
        lf = dict(zip(life_jobs, lf))

    def save(s, w, i, q=Q, prof=dc):
        return 100 * (1 - res[s, prof, w, i, q]["j_per_work"]
                      / res[ref, prof, w, i, Q]["j_per_work"])

    rows = []
    for w in WORKLOADS:
        for s in v2.STEPS:
            sv = [save(s, w, i) for i in SEEDS]
            rs = [res[s, dc, w, i, Q] for i in SEEDS]
            rows.append((w, s.name, st.mean(r["j_per_work"] for r in rs),
                         st.mean(sv), ci95(sv), max(r["delay_ms"] for r in rs),
                         max(r["peak_w"] for r in rs), max(r["tmax_c"] for r in rs)))
    write_csv("v2_energie.csv", ("sarcina", "configuratie", "j_per_lucru",
              "economie_pct", "ic95", "intarziere_max_ms", "varf_w", "tmax_c"), rows)
    by = {(r[0], r[1]): r for r in rows}
    write_tex("v2_energie.tex", [(s.name, *(
        "--" if s.name == "E" else f"{num(by[w, s.name][3])} $\\pm$ {num(by[w, s.name][4])}"
        for w in WORKLOADS)) for s in v2.STEPS])

    abl = [
        (f, *(st.mean(save(v2.V3, w, i) - save(v2.without(f), w, i)
                      for i in SEEDS[:2]) for w in ("ai", "mixt"))) for f in v2.FLAGS]
    write_csv("v2_ablatie.csv", ("eliminat", "pierdere_ai_pp", "pierdere_mixt_pp"), abl)
    write_tex("v2_ablatie.tex", [(r"\texttt{%s}" % a, num(b), num(c)) for a, b, c in abl])

    rows = [(k, *(save(v2.V3, "mixt", SEEDS[0], q) for kk, _, q in qs if kk == k))
            for k in SENS]
    write_csv("v2_sensibilitate.csv", ("parametru", "pesimist", "optimist"), rows)
    write_tex("v2_sensibilitate.tex", [
        (r"\texttt{%s}" % k.replace("_", r"\_"), num(a), num(b)) for k, a, b in rows])
    write_csv("v2_pesimist.csv", ("sarcina", "economie_pct"), [
        (w, st.mean(save(v2.V3, w, i, WORST) for i in SEEDS)) for w in ("ai", "mixt")])
    write_csv("v2_profile.csv", ("profil", "economie_pct", "ic95", "varf_w"), [
        (p, st.mean(sv), ci95(sv), max(res[v2.V3, p, "mixt", i, Q]["peak_w"] for i in SEEDS))
        for p in PROFILES for sv in [[save(v2.V3, "mixt", i, prof=p) for i in SEEDS]]])

    rows = []
    for prof in PROFILES:
        flat = replace(PROFILES[prof], nominal_w=PROFILES[prof].cap_w,
                       boost_w=PROFILES[prof].cap_w)
        base = v2.sustained(ref, flat)[0]
        for name, s, q in [(s.name, s, Q) for s in v2.STEPS] + [("pesimist", v2.V3, WORST)]:
            x = v2.sustained(s, flat, q=q)
            rows.append((prof, name, x[0], x[0] / base, *x[1:]))
    write_csv("v2_debit.csv", ("profil", "configuratie", "debit", "raport_vs_E",
              "frecventa", "tensiune", "tmax_c", "putere_w"), rows)
    write_tex("v2_debit.tex", [
        (p if n == "E" else "", n, num(x, 2), num(r, 2), num(t, 0), num(w, 0))
        for p, n, x, r, _f, _v, t, w in rows if n in ("E", "VdoC-3", "pesimist")])

    write_csv("v2_viata.csv", ("configuratie", "eta_ani", "an", "debit_mediu_pct",
              "cipuri_peste_95_pct", "debit_absolut"), [
        (c, eta, y, *r) for (c, _, _, eta), rr in lf.items() for y, r in enumerate(rr)])
    write_tex("v2_viata.tex", [
        (c if eta == 15 else "", num(eta, 0), num(rr[5][0]), num(rr[10][0]),
         num(rr[15][0]), num(rr[10][1], 0))
        for (c, _, _, eta), rr in lf.items()])
    for (c, _, _, eta), rr in lf.items():
        if eta == 15:
            slug = c.lower().replace(" ", "").replace("+", "_")
            write_csv(f"viata_{slug}.csv", ("an", "debit"),
                      [(y, round(r[0], 3)) for y, r in enumerate(rr)])
    for f in ("energie", "ablatie", "sensibilitate", "pesimist", "profile", "debit"):
        print("==", f, "\n" + (OUT / f"v2_{f}.csv").read_text())
    for (c, _, _, eta), rr in lf.items():
        print(f"{c:22} eta={eta:.0f}", [tuple(round(x, 2) for x in rr[y]) for y in (0, 5, 10, 15)])


if __name__ == "__main__":
    main()
