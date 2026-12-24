"""Decodor Union-Find pentru codul de suprafata rotit, cu numararea operatiilor.

Algoritmul: Delfosse si Nickerson 2021. Zgomot fenomenologic: la fiecare ciclu,
fiecare qubit de date si fiecare masuratoare gresesc cu probabilitatea p; ultimul
ciclu este masurat perfect. Se decodeaza un singur tip de eroare (X sau Z).
"""
import math
import random


class Graph:
    """Varfuri = masuratori (timp, verificare); muchii = erori posibile."""

    def __init__(self, d, rounds):
        self.d, self.rounds = d, rounds
        cell = {}
        for i in range(1, d):
            for j in range(d + 1):
                if (i + j) % 2 == 0:
                    cell[i, j] = len(cell)
        self.checks = n = len(cell)
        self.border = n * rounds               # de aici incep varfurile virtuale
        self.ends, self.top = [], []           # muchie -> varfuri; atinge randul 0
        self.adj = [[] for _ in range(n * rounds)]
        for t in range(rounds):
            for r in range(d):
                for c in range(d):
                    near = [cell[x] for x in ((r, c), (r, c + 1), (r + 1, c),
                                              (r + 1, c + 1)) if x in cell]
                    v = [t * n + k for k in near]
                    if len(v) == 1:            # muchie spre marginea codului
                        v.append(self.border + len(self.ends))
                    self._edge(v, r == 0)
            if t + 1 < rounds:                 # eroare de masurare
                for k in range(n):
                    self._edge([t * n + k, (t + 1) * n + k], False)

    def _edge(self, v, top):
        e = len(self.ends)
        self.ends.append(tuple(v))
        self.top.append(top)
        for x in v:
            if x < self.border:
                self.adj[x].append(e)


def sample(g, p, rng):
    """Muchiile cu eroare; salturi geometrice, deci cost proportional cu erorile."""
    out, e, k = [], -1, math.log(1 - p)
    while True:
        e += 1 + int(math.log(1 - rng.random()) / k)
        if e >= len(g.ends):
            return out
        out.append(e)


def syndrome(g, errors):
    hot = set()
    for e in errors:
        for v in g.ends[e]:
            if v < g.border:
                hot ^= {v}
    return hot


def decode(g, hot, full=None):
    """Intoarce (muchiile corectiei, operatii elementare, pasi de crestere).

    O operatie = un acces la starea unui varf, a unei muchii sau a unui grup.
    `full`, daca este dat, primeste muchiile complet crescute.
    """
    ops = steps = 0
    parent, size = {v: v for v in hot}, dict.fromkeys(hot, 1)
    odd = dict.fromkeys(hot, True)             # radacina -> paritate
    edge_of = dict.fromkeys(hot, False)        # radacina -> atinge marginea
    front = {v: [v] for v in hot}
    grown, full = {}, [] if full is None else full
    border, ends, adj = g.border, g.ends, g.adj
    ops += 4 * len(hot)

    def find(v):
        nonlocal ops
        root = v
        while parent[root] != root:
            root = parent[root]
            ops += 1
        while parent[v] != root:
            parent[v], v = root, parent[v]
            ops += 1
        ops += 1
        return root

    active = list(hot)
    while active:
        steps += 1
        done = []
        for root in active:                    # fiecare grup impar creste
            keep = []
            for v in front[root]:
                open_edges = False
                for e in adj[v]:
                    ops += 1
                    s = grown.get(e, 0)
                    if s < 2:
                        grown[e] = s + 1
                        ops += 1
                        if s == 1:
                            done.append(e)
                        else:
                            open_edges = True
                if open_edges:
                    keep.append(v)
            front[root] = keep
        for e in done:                         # unirea grupurilor atinse
            a, b = ends[e]
            full.append(e)
            ra = None
            for v in (a, b):
                if v < border and v not in parent:
                    parent[v], size[v], odd[v] = v, 1, False
                    edge_of[v], front[v] = False, [v]
                    ops += 4
            ra = find(a)
            if b >= border:
                edge_of[ra] = True
                ops += 1
                continue
            rb = find(b)
            if ra != rb:
                if size[ra] < size[rb]:
                    ra, rb = rb, ra
                parent[rb] = ra
                size[ra] += size[rb]
                odd[ra] ^= odd[rb]
                edge_of[ra] |= edge_of[rb]
                front[ra] += front[rb]
                ops += 5
        active = list({r for r in map(find, active) if odd[r] and not edge_of[r]})
        ops += len(active)

    # Decojirea: arbore de acoperire, apoi frunzele catre radacina
    near = {}
    for e in full:
        for v in ends[e]:
            near.setdefault(v, []).append(e)
        ops += 2
    seen, left, fix = set(), set(hot), []
    starts = [v for v in near if v >= border] + [v for v in near if v < border]
    for s in starts:
        if s in seen or (s < border and s not in parent):
            continue
        if s >= border:
            inner = ends[near[s][0]][0]
            if inner in seen:                  # grupul are deja o iesire la margine
                continue
        seen.add(s)
        order, i = [(s, None, None)], 0
        while i < len(order):
            v = order[i][0]
            i += 1
            for e in near[v]:
                ops += 1
                a, b = ends[e]
                w = b if a == v else a
                if w not in seen and w < border:
                    seen.add(w)
                    order.append((w, e, v))
        for v, e, up in reversed(order[1:]):
            ops += 1
            if v in left:
                left.discard(v)
                fix.append(e)
                if up < border:
                    left ^= {up}
    return fix, ops, steps


def shot(g, p, rng):
    """(eroare logica, operatii, pasi, varfuri aprinse) pentru o fereastra."""
    err = sample(g, p, rng)
    hot = syndrome(g, err)
    fix, ops, steps = decode(g, hot)
    flip = sum(g.top[e] for e in err) + sum(g.top[e] for e in fix)
    return flip % 2, ops, steps, len(hot)


def run(job):
    d, rounds, p, shots, seed = job
    g, rng = Graph(d, rounds), random.Random(f"{d}-{rounds}-{p}-{seed}")
    return [shot(g, p, rng) for _ in range(shots)]


def per_cycle(fail, rounds):
    """Eroarea logica pe ciclu, din eroarea pe fereastra."""
    return (1 - (1 - 2 * min(fail, 0.4999)) ** (1 / rounds)) / 2
