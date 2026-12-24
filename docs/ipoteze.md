# Ipotezele VdoC-2 (fixate înainte de prima rulare a modelului v2)

H1 a fost respinsă: răcirea dirijată și marja adaptivă economisesc sub 7% chiar și ideal.
VdoC-2 schimbă calculul și memoria, nu doar reglajele.

- **H2 (energie):** cu cel puțin 30% mai puțină energie decât E pe sarcinile `ai` și `mixt`,
  la întârziere medie sub 5 ms.
- **H3 (performanță):** debit AI susținut de cel puțin 1,5 ori mai mare decât E, la același plafon de 800 W.
- **H4 (longevitate):** după 10 ani, debitul mediu susținut este de cel puțin 95% din cel inițial.

E = 4 module AI, DVFS per zonă, HBM. VdoC-2 folosește de două ori mai mult siliciu AI; costul se raportează explicit.

## Rezultatul primei iterații (semințele 0-4, 60 s)

H2 respinsă (22,9% pe `ai`, 21,4% pe `mixt`), H3 și H4 confirmate. Datele: `results/iteratia1_energie.csv`.

## Iterația a doua: VdoC-3 (fixată înainte de rulare)

Se adaugă tensiune aproape de prag (f minim 0,2) și oprirea parțială a memoriei și a rețelei inactive.

- **H2b:** același prag ca H2 (30% pe `ai` și `mixt`, întârziere sub 5 ms), verificat pe semințe nefolosite: 100-104.
- H3 și H4 se reverifică cu aceleași praguri. H4 se testează și la sarcină proporțională cu capacitatea mai mare a cipului.

## Rezultatul celei de-a doua iterații (semințele 100-104)

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H2b, `ai` | 30% | 32,4% | trecut |
| H2b, `mixt` | 30% | 28,1% | netrecut, deci H2b este confirmată doar parțial |
| H3, 800 W | 1,5x | 1,93x (1,63x pesimist) | confirmată |
| H4, 10 ani | 95% | 100%; 99,5% la încărcare dublă | confirmată |
