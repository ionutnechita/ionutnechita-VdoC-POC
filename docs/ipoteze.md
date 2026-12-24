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

# Iterația a șasea: VdoC-4 (fixată înainte de rulare)

VdoC-4 adună concluziile capitolelor anterioare:

- stratul 2: electrozi și umiditate pentru protecție, OECT doar pentru diagnostic periodic; 1 W în loc de 5 W.
  Senzorii de îmbătrânire pentru marja de tensiune sunt circuite de siliciu din stratul 4;
- stratul 3: chiplet decodor, 14 W + 5 W legătură la 880 de qubiți logici; 1 W când nu există QPU (ipoteză);
- limitatorul nu reduce puterea decodorului, pentru că un decodor încetinit acumulează restanțe;
- două ediții din aceleași chipleturi: **Max** (8 module AI, toate strategiile) și **Eco** (vezi H9d).

Referința este **E\***: E cu stratul 3 oprit în același fel. Oprirea lui nu este un merit al lui VdoC-4,
deci nu trebuie să apară drept câștig. Se raportează și comparația cu E inițial.

- **H9a (energie):** Max consumă cu cel puțin 30% mai puțin decât E\* pe `ai` și pe `mixt`, la
  întârziere sub 5 ms. Semințe noi: 200-204.
- **H9b (urme reale):** Max consumă cu cel puțin 25% mai puțin decât E\* pe `conv` și pe `code`, la 40%,
  fără întârziere mai mare. 12 ferestre noi, între cele folosite la H5.
- **H9c (integrare):** cu decodorul la 880 de qubiți logici, Max păstrează cel puțin 95% din debitul
  susținut al lui VdoC-3 (7,70) sub 800 W, iar limitatorul nu lasă nicio fereastră de 10 µs peste 800 W
  la salturi de 1050 W (20 de semințe).
- **H9d (cost):** Eco are un cost total pe 5 ani (preț + energie), la aceeași sarcină (`conv`, 40%), cu cel
  puțin 10% mai mic decât E\*. Ediția se alege pe ferestrele vechi (4-8 module, cu sau fără memorie 3D,
  calcul analogic și supape) și se verifică pe cele noi.

Cei 400 $ de echipare suplimentară se împart, ca ipoteză: memorie 3D 200, analogic 100, supape 100.
Se reverifică H4 (95% din debit după 10 ani) pentru ambele ediții.

## Rezultatul iterației a șasea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H9a, `ai` / `mixt` față de E\* | 30% | 35,2% / 31,0% | confirmată |
| H9b, `conv` / `code` față de E\* | 25% | 26,2% / 26,7%; întârziere mai mică | confirmată, la limită |
| H9c, debit cu decodorul pornit | 95% din VdoC-3 | 99,5%; nicio fereastră peste 800 W | confirmată |
| H9d, costul Eco pe 5 ani | 10% | 5,4% | respinsă |

- Ediția Eco aleasă pe ferestrele vechi: 4 module, fără memorie 3D, calcul analogic sau supape.
- H9b nu mai trece pe `conv` (24,0%) dacă straturile 2 și 3 consumă câte 5 W în repaus, nici cu toate ipotezele
  tehnice nefavorabile (5,5% și 10,4%).
- Corectură: debitele H3 erau calculate la 800 W, dar limitatorul ține consumul la 740 W. La 740 W, raportul față
  de E scade de la 1,93 la 1,82 (VdoC-3 și VdoC-4 Max). H3 rămâne confirmată (prag 1,5).
- H4 reverificată: Eco 100%, Max la încărcare dublă 99,6% după 10 ani (eta = 15 ani).

# Iterația a șaptea: AI și dovezi ZK simultan (fixată înainte de rulare)

Calibrare din zkPHIRE (HPCA 2026, valori la 7 nm, simulate de autori, nu măsurate pe siliciu):

- 0,59 W/mm² fără interfața HBM; proiectul E (75 mm², din care 14,9 mm² interfață) ar consuma 35,5 W, față de cei
  35 W presupuși până acum pentru chipletul ZK (80 mm²). Parametrii rămân neschimbați;
- o dovadă zkEVM (2^27 porți) durează 829 ms pe proiectul de 294 mm². Scalat cu raportul timpilor la 2^24 porți
  (477 ms față de 104 ms, ultimul fiind jumătate din timpul la 2^25), pe un chiplet durează W = 3,81 s la f = 1.

Sarcina: o dovadă la fiecare 12 s (ritmul blocurilor Ethereum), cu termen de 10 s (ținta Ethereum Foundation), peste
urmele `conv` și `code` la 80% din capacitatea lui E. VdoC-4 Max, decodorul pornit, 12 ferestre de 60 s (cele de la H9).

- **H10a (coexistență):** toate dovezile se termină în 10 s, iar întârzierea medie AI crește cu cel mult 10% pe
  fiecare urmă.
- **H10b (prioritate):** dacă limitatorul reduce întâi ZK, nu AI, întârzierea AI pe `code` scade cu cel puțin 10%, iar
  toate dovezile rămân sub 10 s.
- **H10c (ritm):** o dovadă întinsă pe 9 s consumă cu cel puțin 20% mai puțină energie suplimentară decât una executată
  cât mai repede (`conv`), cu toate dovezile sub 10 s.
- **H10d (ediția ZK):** 7 module AI + 3 chipleturi ZK (arie aproape egală) păstrează la 740 W, cu ZK la maximum, cel
  puțin 80% din debitul AI al lui Max în aceleași condiții și consumă cu cel puțin 25% mai puțină energie pe dovadă
  când AI-ul este oprit.

Transparență: înainte de fixare am rulat o singură sondare, care arată că Max păstrează la 740 W un debit de 6,44 cu
CPU și ZK ambele la maximum. De aceea acest număr se raportează, dar nu este o ipoteză.

## Rezultatul iterației a șaptea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H10a, dovezi / întârziere AI | 10 s / +10% | 4,2 s; +8,5% pe `conv`, +1,5% pe `code` | confirmată |
| H10b, ZK redus întâi | -10% pe `code` | -1,4%, iar unele dovezi nu se termină | respinsă |
| H10c, dovada în ritm | 20% | 22,3% (9,8% la o dovadă de 1,5x, -1,1% la 2x) | confirmată, doar la dimensiunea de referință sau mai mică |
| H10d, 7 AI + 3 ZK | 80% din debit; 25% energie | 83,5%; 36,5% | confirmată, la dovezi continue |

Corecturi:

- ultima fereastră `code` folosită la H9b avea 41 s, nu 60 s. Puterea medie pe `code` era subestimată cu 2,7% (E\* 321 W,
  nu 312 W; Max 272 W, nu 265 W). Economiile și verdictul H9b nu se schimbă, fiind raporturi energie/lucru;
- la H10, ultima fereastră este mutată cu 19 s mai devreme, ca să fie completă pe ambele urme.
