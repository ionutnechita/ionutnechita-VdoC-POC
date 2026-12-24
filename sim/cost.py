"""Cost de fabricatie, randament si cost total pe durata de utilizare.

Pretul plachetei este estimarea CSET pentru 5 nm (2020). Celelalte valori sunt
ipoteze. Memoria HBM si serverul, comune ambelor cipuri, nu sunt incluse.
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class CostParams:
    wafer_usd: float = 16988.0
    wafer_mm: float = 300.0
    d0: float = 0.1               # defecte / cm2
    alpha: float = 3.0            # gruparea defectelor
    ai_cm2: float = 1.5
    cpu_cm2: float = 1.2
    zk_cm2: float = 0.8           # E: 4 x 1.5 + 1.2 + 0.8 = 8 cm2
    bond_yield: float = 0.99      # pe chiplet asamblat
    carrier_usd: float = 300.0
    bond_usd: float = 20.0        # pe chiplet
    extra_usd: float = 400.0      # memorie 3D, analogic, supape (doar VdoC-3)
    markup: float = 3.0           # pret de vanzare / cost de fabricatie
    kwh_usd: float = 0.20
    pue: float = 1.3
    years: float = 5.0


def die_yield(c, cm2):
    return (1 + cm2 * c.d0 / c.alpha) ** -c.alpha


def die_cost(c, cm2):
    """Costul unui cip functional, testat inainte de asamblare."""
    mm2 = 100 * cm2
    gross = (math.pi * (c.wafer_mm / 2) ** 2 / mm2
             - math.pi * c.wafer_mm / math.sqrt(2 * mm2))
    return c.wafer_usd / gross / die_yield(c, cm2)


def assembly_yield(c, tiles, spare):
    """CPU si ZK obligatorii; cel mult `spare` module AI pot lipsi."""
    y = c.bond_yield
    ai = sum(math.comb(tiles, k) * (1 - y) ** k * y ** (tiles - k)
             for k in range(spare + 1))
    return y ** 2 * ai


def chip_cost(c, tiles, spare=0, extra=False):
    """Costul de fabricatie pentru un cip vandabil."""
    parts = (tiles * die_cost(c, c.ai_cm2) + die_cost(c, c.cpu_cm2)
             + die_cost(c, c.zk_cm2) + c.carrier_usd + (tiles + 2) * c.bond_usd
             + (c.extra_usd if extra else 0.0))
    return parts / assembly_yield(c, tiles, spare)


def energy_usd(c, watts, years=None):
    return watts / 1000 * 8760 * (years or c.years) * c.pue * c.kwh_usd


def payback_years(c, extra_cost, saved_w):
    return c.markup * extra_cost / energy_usd(c, saved_w, 1.0) if saved_w > 0 else math.inf


def total_per_rate(c, cost, watts, rate):
    return (c.markup * cost + energy_usd(c, watts)) / rate
