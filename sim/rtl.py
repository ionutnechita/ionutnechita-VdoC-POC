"""Prototipul limitatorului (H15) -> results/v12_*    (python3 -m sim.rtl)

Cere Icarus Verilog, Yosys, nextpnr-ecp5 si SymbiYosys in PATH, de exemplu din
OSS CAD Suite. Consumul real si senzorul sunt simulate; nu este o masuratoare.
"""
import json
import random
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import transient as tr
from .run import OUT, num, write_csv, write_tex

RTL = Path(__file__).resolve().parent.parent / "rtl"
W = 16                                             # unitati pe watt
SPLIT = 0.6                                        # partea AI din cerere
TOOLS = ("iverilog", "vvp", "yosys", "nextpnr-ecp5", "sby")


def have(*tools):
    return all(shutil.which(t) for t in tools)


def sh(*cmd, cwd=None):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]}: {(r.stdout + r.stderr)[-2000:]}")
    return r.stdout + r.stderr


def build(tmp):
    exe = Path(tmp) / "tb.vvp"
    sh("iverilog", "-g2012", "-Wall", "-o", exe, RTL / "tb_limiter.v", RTL / "limiter.v")
    return exe


def drive(exe, rows):
    """Ruleaza circuitul; rows = (rst, ai W, cpu W, exempt W, valid, castig, zgomot W, intarziere)."""
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "in.txt", Path(d) / "out.txt"
        a.write_text("".join(
            f"{r} {round(ai * W)} {round(cpu * W)} {round(ex * W)} {v} {round(g * 1024)} {round(z * W)} {dl}\n"
            for r, ai, cpu, ex, v, g, z, dl in rows))
        sh("vvp", "-n", exe, f"+in={a}", f"+out={b}")
        return [(int(t) / W, int(x) / W, int(y) / W, int(p) / W, int(c)) for t, x, y, p, c in
                (line.split() for line in b.read_text().splitlines())]


def jumps(seed, steps=20000, exempt=0.0, gain=1.0, noise=0.0, delay=2):
    """(modelul Python, circuitul) pe aceleasi salturi; rezultatul Python este fara erori de consum."""
    ref = tr.run("reactiv+rampa", seed, steps, trace=steps, exempt_w=exempt, delay_us=delay)["rows"]
    rng = random.Random(1000 + seed)
    rows = [(int(t == 0), (w - exempt) * SPLIT, (w - exempt) * (1 - SPLIT), exempt, 1, gain,
             rng.uniform(-noise, noise), delay) for t, w, _, _ in ref]
    return ref, rows


def windows(power):
    """Cea mai mare medie pe 10 us si cate ferestre trec de 800 W."""
    s, top, bad = sum(power[:10]), 0.0, 0
    for i in range(10, len(power) + 1):
        top, bad = max(top, s / 10), bad + (s / 10 > tr.CAP_W)
        if i < len(power):
            s += power[i] - power[i - 10]
    return top, bad


def case(exe, seeds, **kw):
    """(eroare maxima fata de Python, varf 10 us, ferestre depasite, varf instantaneu, cicluri)."""
    err = top = inst = 0.0
    bad = cyc = off = n = 0
    mean = [0.0, 0.0]
    for s in seeds:
        ref, rows = jumps(s, **kw)
        got = drive(exe, rows)
        assert len(got) == len(ref)
        gap = [abs(a[2] - b[0]) for a, b in zip(ref, got)]
        err, off, n = max(err, max(gap)), off + sum(x > 1 for x in gap), n + len(gap)
        mean = [mean[0] + sum(a[2] for a in ref), mean[1] + sum(b[0] for b in got)]
        high, over = windows([g[3] for g in got])
        top, bad, inst = max(top, high), bad + over, max(inst, max(g[3] for g in got))
        cyc = max(cyc, max(g[4] for g in got))
    return err, top, bad, inst, cyc, 100 * off / n, 100 * (mean[1] / mean[0] - 1)


def scene(exe):
    """AI si CPU cer mult; AI se opreste la 200 us, revine la 400, senzorul cade la 600."""
    rows = [(int(t == 0), 0 if 200 <= t < 400 else 900, 900, 0, int(t < 600), 1.0, 0, 2) for t in range(700)]
    return drive(exe, rows)


def settle(got, start, col, level):
    return next(i for i in range(start, len(got)) if got[i][col] >= level) - start + 1


def fpga(tmp):
    """Sinteza, plasare si rutare pentru ECP5-25F, cu trei seminte."""
    js = Path(tmp) / "limiter.json"
    sh("yosys", "-q", "-p", f"read_verilog {RTL / 'limiter.v'}; synth_ecp5 -top limiter -json {js}")

    def place(seed):
        rep = Path(tmp) / f"rep{seed}.json"
        sh("nextpnr-ecp5", "--25k", "--package", "CABGA381", "--json", js, "--freq", "100", "--seed", seed,
           "--lpf-allow-unconstrained", "--report", rep, "--timing-allow-fail", "--quiet")
        r = json.loads(rep.read_text())
        u = r["utilization"]
        return (seed, u["TRELLIS_COMB"]["used"], u["TRELLIS_FF"]["used"], u["MULT18X18D"]["used"],
                min(f["achieved"] for f in r["fmax"].values()))
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(place, (1, 2, 3)))


def formal(tmp, task):
    d = Path(tmp) / f"sby_{task}"
    out = sh("sby", "-f", "-d", d, RTL / "limiter.sby", task, cwd=RTL)
    return re.search(r"DONE \((\w+)", out).group(1)


def main():
    if not have(*TOOLS):
        raise SystemExit("lipsesc uneltele: " + ", ".join(t for t in TOOLS if not have(t)))
    OUT.mkdir(exist_ok=True)
    ten = range(10)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as pool:
        exe = build(tmp)
        jobs = {"nominal": (ten, {}), "decodor": (ten, {"exempt": 23.0}),
                "robust": (ten, {"gain": 1.1, "noise": 5.0})}
        gains, delays = (1.0, 1.05, 1.1, 1.15, 1.2, 1.3, 1.4, 1.5), (1, 2, 3, 4, 6, 8, 12)
        jobs |= {("castig", g): (range(2), {"gain": g, "noise": 5.0}) for g in gains}
        jobs |= {("intarziere", d): (range(2), {"delay": d, "noise": 5.0}) for d in delays}
        fut = {k: pool.submit(case, exe, s, **kw) for k, (s, kw) in jobs.items()}
        proofs = {t: pool.submit(formal, tmp, t) for t in ("prove", "cover")}
        hw = pool.submit(fpga, tmp)
        res = {k: f.result() for k, f in fut.items()}
        proofs = {k: f.result() for k, f in proofs.items()}
        hw, got = hw.result(), scene(exe)

    head = ("eroare_fata_de_python_w", "varf_10us_w", "ferestre_peste_800", "varf_instant_w", "cicluri",
            "pasi_peste_1w_pct", "diferenta_medie_pct")
    write_csv("v12_plafon.csv", ("caz", *head), [(k, *res[k]) for k in ("nominal", "decodor", "robust")])
    for k, xs in (("castig", gains), ("intarziere", delays)):
        write_csv(f"v12_{k}.csv", (k, *head[1:4]), [(x, *res[k, x][1:4]) for x in xs])
    write_csv("v12_scena.csv", ("t_us", "ai_w", "cpu_w", "total_w"), [(t, g[1], g[2], g[0]) for t, g in enumerate(got)])
    final = got[399][2]
    move = settle(got, 200, 2, .9 * final)
    back = settle(got, 400, 1, .9 * got[599][1])
    safe = next(i for i in range(600, 700) if got[i][0] <= 300) - 600 + 1
    write_csv("v12_mutare.csv", ("ai_catre_cpu_us", "cpu_catre_ai_us", "fara_senzor_us", "cpu_final_w"),
              [(move, back, safe, final)])
    write_csv("v12_fpga.csv", ("samanta", "lut", "bistabile", "inmultitoare", "fmax_mhz"), hw)
    write_csv("v12_formal.csv", ("sarcina", "rezultat"), list(proofs.items()))
    write_tex("v12_plafon.tex", [(n, num(res[k][1], 0), str(res[k][2]), num(res[k][3], 0)) for n, k in (
        ("nominal", "nominal"), ("cu decodor", "decodor"), ("consum +10\\%, zgomot", "robust"))])
    for f in ("plafon", "castig", "intarziere", "mutare", "fpga", "formal"):
        print("==", f, "\n" + (OUT / f"v12_{f}.csv").read_text())


if __name__ == "__main__":
    main()
