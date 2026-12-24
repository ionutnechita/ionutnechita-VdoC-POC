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

# Iterația a treia: sarcini reale și cost (fixată înainte de rulare)

Sarcini: urmele Azure de inferență LLM din 2023 (`conv` și `code`), 12 ferestre de 60 s
distribuite uniform pe o oră. Lucrul unei cereri = tokeni de intrare + 8 x tokeni generați.
Cererea medie pe oră este 40% din capacitatea lui E. E primește sarcina împărțită perfect egal
între cele 4 module, ceea ce îl avantajează.

- **H5 (sarcini reale):** VdoC-3 consumă cu cel puțin 25% mai puțină energie pe lucru decât E pe
  ambele urme, fără întârziere medie mai mare.
- **H6a (amortizare):** la aceeași sarcină (`conv`, 40%), costul suplimentar al lui VdoC-3 se
  recuperează din energie în cel mult 5 ani.
- **H6b (cost pe debit):** la debit maxim susținut, costul total pe 5 ani (cip + energie) pe
  unitatea de debit este cu cel puțin 15% mai mic decât la E.

## Rezultatul iterației a treia

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H5, `conv` / `code` | 25% | 23,1% / 23,2%; întârziere mai mică | respinsă |
| H6a, amortizare | 5 ani | 15,5 ani (7,7-31,0 în analiza de sensibilitate) | respinsă |
| H6b, cost pe debit | 15% | 21,7% (8,3% pesimist) | confirmată |

# Iterația a patra: straturile 2 și 3 (fixată înainte de rulare)

Strat 2: scurgeri de lichid de 0,1-100 µL/min într-un pachet etanș. O scurgere este detectată
„la timp" dacă alarma vine cu cel puțin 10 s înainte de scurtcircuit. Pragul senzorului de
umiditate este calibrat la o alarmă falsă pe an. Senzor OECT nou.

- **H7a:** umiditate + OECT detectează la timp cel puțin 95% din scurgerile periculoase.
- **H7b:** OECT adaugă cel puțin 10 puncte procentuale față de umiditate singură.

Se raportează și: pachet ventilat, OECT la 16 și 30 de zile, un electrod rezistiv simplu în locul OECT.

Strat 3: fără ipoteză. Limitele rezultă direct din latențele publicate, deci un prag „fixat
înainte" nu ar fi un test real.

## Rezultatul iterației a patra

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H7a, detecție la timp | 95% | 98,1% | confirmată |
| H7b, câștig față de umiditate | 10 pp | 49,4 pp | confirmată |

Limite: OECT la 16 zile 49,5%, la 30 de zile 48,7%; umiditate + electrod 98,9%.
Corectură între rulări: sensibilitatea OECT îmbătrânit fusese citită greșit din articol (76% și 56%
în loc de 34% și 27%). H7a și H7b folosesc un senzor nou și nu sunt afectate.

# Iterația a cincea: decodor de erori cuantice (fixată înainte de rulare)

Decodor Union-Find real pentru codul de suprafață rotit, cu zgomot fenomenologic (eroare p pe
qubit și pe măsurătoare, la fiecare ciclu de 1,1 µs). Operațiile elementare sunt numărate în cod.
Decodarea continuă folosește ferestre de 2d cicluri, din care d sunt definitive. Fiecare qubit
logic cere două decodoare (X și Z). Pe modulele AI presupunem 20 pJ pe operație și 5% utilizare,
deoarece codul este neregulat: 75 W / 20 pJ x 5% = 1,9 x 10^11 operații/s pe modul.

- **H8a (corectitudine):** la p = 1%, eroarea logică pe ciclu scade de cel puțin 2 ori la fiecare
  creștere a distanței cu 2 (medie geometrică, d = 3-9).
- **H8b (capacitate):** la d = 25 și p = 0,5%, VdoC-3 decodează în timp real cel puțin 880 de
  qubiți logici sub 800 W, adică limita legăturii de 5 W.
- **H8c (latență):** la d = 25 și p = 0,5%, 99,9% din ferestre sunt decodate de un singur fir, la
  1 ns pe operație, în mai puțin de d cicluri (27,5 µs), deci fără să se acumuleze întârziere.

Comparație raportată indiferent de rezultat: un ASIC dedicat publicat (0,06 mm², 8 mW).

## Rezultatul iterației a cincea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H8a, scăderea erorii la p = 1% | 2x | 2,96x | confirmată |
| H8b, qubiți logici în timp real | 880 | circa 1520 (304 la utilizare 1%) | confirmată, dependentă de ipoteze |
| H8c, latența la 99,9% | 27,5 µs | 17,0 µs (36,7 µs la p = 1%) | confirmată |

Comparația cu ASIC-ul: 463 W pe module AI față de circa 14 W, deci arhitectura primește un chiplet decodor.
