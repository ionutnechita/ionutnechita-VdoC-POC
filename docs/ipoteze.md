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

# Iterația a opta: calcul clasic de 21 de ori mai rapid (fixată înainte de rulare)

Ținta de 21x este cerută de autor. Referința externă: un Xeon 6767P (64 de nuclee, 350 W), cu SPECrate2017_int_base
668 publicat. Chipletul CPU dens este calibrat pe EPYC 9996 „Venice" (8 chipleturi a 32 de nuclee, 600 W):

- 2 x EPYC 9965 = 3190 publicat; Venice este cu 93% mai rapid (test Tom's Hardware, SPEC CPU 2026, raport aplicat
  la SPEC 2017), deci circa 3078 pe procesor, adică 385 pe chiplet = 0,576 Xeon la f = 1;
- putere: 50 W dinamic + 12 W scurgeri pe chiplet (parametrii existenți); arie 155 mm², cât un modul AI;
- verificare: modelul cu 8 chipleturi la f = 1 trebuie să dea 600 W +/- 15%, altfel calibrarea este respinsă.

Ediția **Clasic** are 9 chipleturi CPU în locul celor 8 module AI și al celui CPU. Ediția **Hibrid** are 4 module AI
și 5 chipleturi CPU. Punct de lucru: 740 W.

- **H11a:** Clasic este de cel puțin 21 de ori mai rapid decât un Xeon 6767P la programe generale (SPECrate).
- **H11b:** Clasic este de cel puțin 21 de ori mai rapid decât partea CPU a lui VdoC-4 Max (un chiplet).
- **H11c:** cu acceleratoare de 20x (ipoteză, 10% din putere) pentru tot calculul specific și taxele de centru de date
  din profilul Google al platformelor de date (58-68% din cicluri), Clasic ajunge la 21x față de Xeon.
- **H11d (adaptare):** pe Hibrid, mutarea întregului buget spre sarcina activă crește debitul cu cel puțin 25% față de
  o împărțire fixă a puterii în două (media dintre „doar AI" și „doar clasic").

Transparență: un calcul pe hârtie, făcut înainte, indica circa 5x pentru H11a. Pragul rămâne cel cerut.
Se raportează și limita: câte chipleturi ar încăpea pe disc (24) și ce putere ar cere 21x.

## Rezultatul iterației a opta

Prima calibrare a fost respinsă: 722 W în loc de 600 W (+20%, toleranță 15%). Puterea chipletului CPU a fost redusă cu
13%, ca modelul să dea 600 W fără pierderile de conversie de 9%, pe care puterea nominală a lui Venice nu le include.

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H11a, programe generale față de Xeon | 21x | 5,2x (7,3x cu discul plin) | respinsă |
| H11b, față de partea CPU a lui Max | 21x | 9,0x (12,7x cu discul plin) | respinsă |
| H11c, platforme de date cu acceleratoare | 21x | 10,9-13,8x | respinsă |
| H11d, adaptare pe Hibrid | 25% | 6,0% | respinsă |

- 21x ar cere 2000-2800 W la programe generale sau ca circa 81% din timp să fie preluat de circuite dedicate.
- Explorare după rezultate (nu ipoteză): ediția Universal, 8 module AI + 9 chipleturi CPU, are și debitul AI al lui
  Max, și cele 5,2x ale lui Clasic, pe rând; adaptarea aduce 57% față de o împărțire fixă a puterii.

# Iterația a noua: VdoC-5, ținta 2029 (fixată înainte de rulare)

Autorul cere de 4 ori performanța unui EPYC 9996 „Venice" în circa 800 W, cu reconfigurare după sarcină.

- **Proces A14** (TSMC, producție anunțată 2028): putere x0,7 la aceeași viteză, densitate x1,2. Sunt promisiuni ale
  producătorului (până la 30%). Memoria și comunicația nu se scalează.
- **Blocuri reconfigurabile** lângă nuclee, după ExoCore (ASPLOS 2016), valori pentru SPECint: pe nucleu mare 1,25x viteză
  și 1,5x eficiență (varianta de bază); pe nucleu mic 1,6x și 1,6x (varianta optimistă). Arie +25% (ipoteză).
- **Disc de 90 mm**, acoperit 80% (dreptunghiuri pe cerc): 50,9 cm². Limita anterioară, 24 de chipleturi pe 70 mm,
  presupunea o acoperire de 97% și este deci prea optimistă; la 80% ar fi 19.
- **VdoC-5 Clasic:** tot discul cu chipleturi CPU. **VdoC-5 Vibrant:** 8 module AI, 3 cm² pentru ZK și decodor, restul CPU.
- Lucrul la 740 W; performanța este raportată la un procesor Venice (4,61 Xeon).

- **H12a:** Clasic ajunge la 4x Venice la programe generale (varianta de bază).
- **H12b:** Clasic ajunge la 4x Venice la platforme de date, pentru ambele capete ale intervalului Google (58% și 68%).
- **H12c:** Vibrant are, pe rând, cel puțin debitul AI al lui VdoC-4 Max (7,40) și cel puțin 2x Venice la programe generale.
- **H12d:** față de un succesor al lui Venice pe A14 (estimat la 1,15 x 1,2 = 1,38 Venice), Clasic este de cel puțin 2 ori
  mai rapid la programe generale.

Transparență: o explorare anterioară, fără blocuri reconfigurabile și cu 29 de chipleturi, dădea 2,2x la programe generale.

## Rezultatul iterației a noua

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H12a, Clasic la programe generale | 4x Venice | 2,4x (2,6x cu reconfigurare optimistă) | respinsă |
| H12b, Clasic la platforme de date | 4x la 58% și 68% | 4,8x și 6,1x | confirmată |
| H12c, Vibrant: AI și programe generale, pe rând | 7,40 și 2x | 8,0 și 2,24x | confirmată |
| H12d, Clasic față de succesorul lui Venice pe A14 | 2x | 1,74x | respinsă |

- Explorare după rezultate: 4x la programe generale cere circa 1400 W, sau reconfigurare optimistă și o energie a
  memoriei și comunicației redusă cu 70-80%.
- H12b rămâne la 4,2x și fără blocurile reconfigurabile, deci nu depinde de ele.

## Corecție: rezultatul oficial al lui Venice

SPEC a publicat 5470 pentru două EPYC 9996 (SPECrate2017_int_base). Noi îl estimasem la 6157 (3190 x 1,93), cu 12,6% prea
mult. Rapoartele față de Venice și față de VdoC-4 Max nu se schimbă; cele față de Xeon scad cu 11%. Verdictele rămân.

# Iterația a zecea: memoria lui VdoC-5 (fixată înainte de rulare)

Date măsurate: la EPYC 9996, trecerea de la DDR5-8000 la MRDIMM-12800 mărește banda cu 58%, scurtează compilarea nucleului
Linux de la 99,4 la 93,9 s și un calcul OpenFOAM cu 21% (StorageReview; platforme diferite). De aici, cu MRDIMM, timpul
petrecut așteptând banda este de circa 9,5% la programe generale și 46% la cele limitate de memorie.

Memoria 3D: DRAM lipit direct peste chipleturi, 0,66-0,88 pJ/bit, adică 17-23% din energia HBM. Ipoteze ale noastre: 85% din
accesări servite local (60-95%), 80% din traficul rețelei este trafic de memorie, 4 straturi DRAM, 0,24 Gb/mm² cu 80% arie
utilă, 0,03 W/GB în repaus, rezistență termică 0,2 K cm²/W (pesimist 0,6). Cerința AI este cea a unui H100: 3,35 TB/s la un
debit de 7,4 (echivalență presupusă).

- **H13a:** doar cu memoria externă a lui Venice (16 canale MRDIMM), Clasic păstrează cel puțin 90% din cele 2,4x.
- **H13b:** memoria 3D reduce cu cel puțin 70% energia memoriei și comunicației pe unitatea de lucru.
- **H13c:** cu memoria 3D, Clasic ajunge la 4x Venice la programe generale (reconfigurare de bază).
- **H13d:** DRAM-ul lipit rămâne sub 85 °C, în ambele ediții, la 740 W.
- **H13e:** pe Vibrant cu memorie 3D, AI și clasic simultan pierd cel mult 5% din cauza benzii.

Transparență: un calcul pe hârtie făcut înainte de rulare sugera că H13a, H13b și H13c vor fi la limită sau respinse.

## Rezultatul iterației a zecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H13a, doar memoria externă a lui Venice | 90% din 2,4x | 2,1x (88%) | respinsă |
| H13b, energia memoriei și comunicației | -70% | -49% (-68% cu totul optimist) | respinsă |
| H13c, 4x Venice la programe generale | 4x | 3,2x (4,2x cu totul optimist) | respinsă |
| H13d, DRAM sub 85 °C | 85 °C | 63 °C (77 °C pesimist) | confirmată |
| H13e, AI și clasic simultan | pierdere de cel mult 5% | 0% (62% fără memoria 3D) | confirmată |

- Fracția de așteptare la programe generale este 10,1%, nu 9,5% cât era notat înainte de rulare.
- H12b presupunea memorie nelimitată. Cu memoria externă a lui Venice, platformele de date dau 3,5-4,0x, deci pragul nu mai
  este atins la 58%; cu memoria 3D dau 6,2-7,7x.
- Cifre corectate în iterația a opta (calibrarea SPEC oficială): H11a 4,6x (6,5x cu discul plin), H11c 9,7-12,3x, acoperire
  necesară 83%, 21x la 2400-3200 W.

# Iterația a unsprezecea: costul lui VdoC-5 (fixată înainte de rulare)

Modelul de randament și cost este cel din iterația a treia. Prețuri (estimări din presă, nu prețuri oficiale): plachetă A14
45 000 $ (35 000 optimist), N2 30 000 $, D0 = 0,1/cm² pentru toate. Venice: 8 chipleturi de 1,55 cm² pe N2 și 2 cipuri
I/O de 3,75 cm² pe N6; preț de listă 14 904 $. Proiectarea unui cip de 2 nm: 725 mil. $ (IBS). H100: 30 000 $.

Ipoteze ale noastre: plachetă DRAM 5000 $, D0 DRAM 0,05, 10 $ și randament 98% la fiecare strat lipit, 20 $ și 99% la
fiecare chiplet așezat, disc 800 $, răcire și supape 1000 $, plachetă N6 10 000 $, capsulă Venice 150 $, server fără memorie
5000 $ de procesor (8000 $ pentru VdoC-5). Memoria externă este considerată egală la aceeași muncă și nu este inclusă.
Un chiplet din circa 15 poate lipsi; performanța este cea garantată, cu chipleturile lipsă.

Două moduri de a fixa prețul: **adaos 3** (cel folosit în articol) și **adaosul lui Venice** (preț de listă / cost).
Costul total pe 5 ani = preț + server + energie (0,20 $/kWh, PUE 1,3), pe unitatea de performanță generală.

- **H14a:** costul de fabricație pe performanță al lui Clasic este de cel mult 1,5 ori cel al lui Venice.
- **H14b:** la adaos 3, costul total pe performanță este cu cel puțin 20% mai mic decât la Venice.
- **H14c:** la adaosul lui Venice, costul total pe performanță nu este mai mare decât la Venice.
- **H14d:** o ediție cu mai puține chipleturi are un cost total pe performanță cu cel puțin 10% mai mic decât discul plin
  (adaos 3).
- **H14e:** Vibrant, folosit jumătate din timp pentru AI și jumătate pentru programe clasice, costă în 5 ani cel mult 70% din
  echipamentul separat (un H100 și procesoare Venice de aceeași performanță, cu 30% din putere în repaus; adaos 3).

## Rezultatul iterației a unsprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H14a, cost de fabricație pe performanță | 1,5x Venice | 2,5x | respinsă |
| H14b, cost total pe performanță, adaos 3 | -20% | -43% | confirmată |
| H14c, același, la adaosul lui Venice (11) | cel mult egal | +57% | respinsă |
| H14d, ediție mai mică față de discul plin | -10% | -6,5% (20 de chipleturi) | respinsă |
| H14e, Vibrant față de echipament separat | 70% | 42% (116% la adaosul lui Venice) | confirmată |

- Costul total este egal cu al lui Venice la un adaos de 6,4. Cu toate valorile pesimiste, H14b cade (-57%).
- Față de succesorul estimat al lui Venice (1,38x, la același preț și consum), câștigul scade de la 43% la 22%.
- În prima rulare, plafonul pesimist pentru DRAM era de 45 000 $ pe plachetă, adică de trei ori peste prețul de contract după
  adaos; l-am corectat la 15 000 $ (circa 28 $/GB după adaos). Verdictele nu depind de el.

# Iterația a douăsprezecea: prototipul limitatorului (fixată înainte de rulare)

Circuitul `rtl/limiter.v` face la fiecare 1 µs trei lucruri: reduce limita când puterea măsurată trece de 740 W, limitează
creșterea la 20 W/µs și împarte bugetul între AI și CPU (fiecare are garantată jumătate; ce nu folosește trece la
celălalt). Calculează în virgulă fixă, cu pas de 1/16 W, la 100 MHz. Dacă senzorul nu mai răspunde 4 µs, coboară la 300 W.
Referința este modelul Python din `sim/transient.py` (senzor cu 2 µs întârziere, salturi până la 1050 W).

- **H15a (fidelitate):** circuitul urmează modelul Python cu o eroare de cel mult 1 W la fiecare pas, pe 10 secvențe de 20 ms.
- **H15b (plafon):** pe aceleași secvențe, nicio fereastră de 10 µs nu trece de 800 W, nici cu decodorul de 23 W exceptat.
- **H15c (robustețe):** plafonul rezistă și când consumul real este cu 10% peste cel comandat, iar senzorul are zgomot de
  +/-5 W. Se caută și eroarea maximă suportată.
- **H15d (mutarea bugetului):** când AI se oprește, CPU primește cel puțin 90% din noul buget în cel mult 10 µs.
- **H15e (mărime):** după plasare și rutare pe un FPGA ECP5-25F, circuitul are cel mult 1000 de LUT și trece de 100 MHz.
- **H15f (demonstrație formală):** pentru orice intrări, suma celor două bugete nu trece de total, totalul nu crește cu mai
  mult de 20 W pe pas, iar fără senzor totalul ajunge la cel mult 300 W.

## Rezultatul iterației a douăsprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H15a, fidelitate față de Python | 1 W la fiecare pas | cel mult 9,8 W; 17% din pași peste 1 W | respinsă |
| H15b, plafon pe 10 µs | 0 ferestre peste 800 W | 0, vârf 740 W (și cu decodor) | confirmată |
| H15c, consum +10% și zgomot | 0 ferestre | 0, vârf 745 W; rezistă și la +50% | confirmată |
| H15d, mutarea bugetului AI către CPU | 10 µs | 1 µs, la nivelul comenzii | confirmată |
| H15e, mărime și viteză pe ECP5-25F | 1000 LUT, 100 MHz | 727 LUT, 131-139 MHz | confirmată |
| H15f, demonstrație formală | toate proprietățile | demonstrate prin inducție | confirmată |

- Cauza la H15a: limitarea la 1/16 W. Când Python vede 740,07 W și reacționează, circuitul vede 740,0 W și reacționează un
  pas mai târziu. Puterea medie diferă cu 0,01%.
- Prima variantă a circuitului ajungea doar la 77,7 MHz; am împărțit calculele în mai mulți pași.
- Explorare: limita este întârzierea senzorului. Plafonul rezistă până la 4 µs și cade la 6 µs.
- Totul este simulare, sinteză și demonstrație formală; nimic nu a fost măsurat pe o placă reală.

## Recitirea critică a articolului

- Contradicție găsită: profilul `datacenter` permite peste 650 W doar 10 s, dar debitele „susținute" (H3, H6b, H9c și tot
  VdoC-5) sunt calculate la 740 sau 800 W continuu. Simulările în timp respectă regula de 10 s. Verdictele nu se schimbă,
  pentru că ipotezele cereau explicit aceste puteri, dar condiția este acum scrisă în articol.
- Explorare adăugată ulterior (`v6_continuu.csv`, `v10_putere.csv`), nu ipoteză: la 650 și 500 W continuu, Max are 1,65 și
  1,50 față de E, iar VdoC-5 cu memorie 3D are 2,9 și 2,3 față de Venice (la 600 W).
- Prețul de 45 000 $ pentru A14 vine dintr-un zvon despre „noduri mai avansate"; Tom's Hardware îl leagă de A16. Rămâne valoarea
  de bază, iar cazul de 60 000 $ era deja testat (câștigul H14b scade de la 43% la 38%).

# Iterația a treisprezecea: profilul de 740 W continuu (fixată înainte de rulare)

Profil nou, `continuu`: 740 W fără limită de timp (punctul de lucru al limitatorului); plafonul absolut rămâne 800 W.
Sarcina este maximă tot timpul: toate modulele AI la VdoC-4 Max (decodor pornit, CPU și ZK la 30%), toate chipleturile
CPU la VdoC-5 Clasic cu memorie 3D. Îmbătrânirea de până acum presupunea sarcină de 50% la Max și nu a fost calculată la VdoC-5.

Știm deja, din regim staționar: 7,26 la Max și 57 °C; 45 °C la Clasic, cu apă la 30 °C. Nu știm nimic despre îmbătrânire la
sarcină plină sau despre apă caldă.

- **H16a (în timp):** într-o simulare de 10 minute la cerere maximă, Max păstrează cel puțin 95% din debitul staționar de 7,26,
  sub 95 °C. Se raportează și ce face profilul vechi în aceleași condiții.
- **H16b (apă caldă):** cu lichid la 45 °C în loc de 30 °C, Max și VdoC-5 Clasic păstrează fiecare cel puțin 95% din
  performanță, iar DRAM-ul lipit rămâne sub 85 °C.
- **H16c (îmbătrânire, Max):** după 10 ani la 740 W continuu, cu eta = 15 ani (cazul sever), Max păstrează în medie cel puțin
  95% din debitul inițial.
- **H16d (îmbătrânire, VdoC-5):** în aceleași condiții, Clasic păstrează în medie cel puțin 95% din performanță.

Calibrarea îmbătrânirii nu se schimbă: cel mai solicitat modul din E, la sarcina lui de 50%. Când un modul cedează, celelalte
urcă în frecvență în limita celor 740 W, iar uzura lor se recalculează.

Fără ipoteză, doar calcul: costul pe 5 ani și pe debit la 500, 650 și 740 W continuu și cât poate costa răcirea în plus
înainte ca 740 W să nu mai merite.

## Rezultatul iterației a treisprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H16a, 10 minute la maximum | 95% din 7,26, sub 95 °C | 99,9%, 57 °C (profilul vechi: 658 W, 90,3%) | confirmată |
| H16b, lichid la 45 °C | 95%, DRAM sub 85 °C | Max 96,0%, Clasic 95,1%, DRAM 59 °C | confirmată, la limită |
| H16c, Max după 10 ani, cazul sever | 95% | 89,9% (98,1% la eta = 30) | respinsă |
| H16d, VdoC-5 Clasic după 10 ani | 95% | 99,9% | confirmată |

- Longevitatea de peste 99% de la H4 și de la VdoC-4 era calculată la circa jumătate de sarcină; articolul spune acum asta.
- Combinația apă caldă și sarcină plină distruge Max: rămân 15% după 10 ani. Clasic păstrează 99,0%.
- Explorare după aflarea rezultatului: Max trece de 95% până la circa 700 W; la 650 W păstrează 98,0%. E la sarcină plină mai
  are 49% după 5 ani și 4% după 10.
- Observație despre simulator: cei 500 W nominali nu limitează nimic cât timp există credit peste 650 W, deci profilul
  `datacenter` impune de fapt doar limita de 10 s peste 650 W.

# Iterația a paisprezecea: module AI de rezervă la Max (fixată înainte de rulare)

VdoC-4 Max primește 1 sau 2 module AI în plus (9 sau 10 în loc de 8), la același plafon de 740 W continuu, cu lichid la 30 °C,
cazul sever (eta = 15 ani) și sarcină maximă. Trei moduri de folosire:

- **toate active:** toate modulele lucrează, mai lent;
- **rezervă rece:** lucrează 8, celelalte sunt oprite și pornesc doar când unul cedează; un modul oprit nu se uzează;
- **rotație:** lucrează 8, dar fiecare modul stă pe rând oprit, deci uzura se împarte egal.

Procentul păstrat se raportează la debitul inițial al aceleiași variante, ca la H16c. Se raportează și debitul absolut.

- **H17a:** cu 9 module, cel puțin un mod păstrează 95% după 10 ani.
- **H17b:** cu 10 module, cel puțin un mod păstrează 95% după 10 ani.
- **H17c:** la 10 module, „toate active" dă după 10 ani un debit absolut mai mare decât „rezervă rece".
- **H17d (cost):** cea mai bună variantă la 740 W costă, pe unitatea de debit livrată în 10 ani, cel mult cât Max cu 8 module la
  650 W. Costul include cipul, serverul (5000 $, ca la Venice) și energia pe 10 ani; debitul ține seama de îmbătrânire.

Pentru cost, toate modulele trebuie să funcționeze la livrare, la toate variantele, pentru că modelul de îmbătrânire pornește cu
toate. De aceea prețul lui Max diferă de cei 4101 $ de până acum. Se folosesc 2000 de cipuri în loc de 400, ca eroarea
statistică să nu decidă verdictul. Aria pe disc se verifică și ea, dar fără ipoteză.

## Rezultatul iterației a paisprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H17a, 9 module | 95% după 10 ani | 95,9% toate active, 96,9% rece, 97,0% rotație | confirmată, la limită |
| H17b, 10 module | 95% după 10 ani | 98,0% toate active, 99,2% rece, 99,4% rotație | confirmată |
| H17c, debit absolut după 10 ani | toate active peste rezervă rece | 7,74 față de 7,19 | confirmată |
| H17d, cost pe debit livrat în 10 ani | cel mult Max la 650 W | 3421 $ față de 3700 $ (-7,5%) | confirmată |

- Cu 2000 de cipuri, Max cu 8 module păstrează 90,4% (89,9% cu 400 de cipuri la H16c).
- 10 module ocupă 47% din disc; prețul crește cu 12%.
- Explorare: 10 module cu apă la 45 °C păstrează doar 29%.

# Iterația a cincisprezecea: Max cu 10 module pe urmele reale (fixată înainte de rulare)

Compar E\*, Eco (4 module), Max 8 și Max 10 pe urmele Azure, în profilul `continuu` (740 W), cu decodorul oprit. Ferestrele de 60 s
sunt noi: încep la 72 s după cele de la H5 și nu se suprapun cu nicio fereastră folosită. Sarcina este procent din capacitatea lui E
și urcă până la 180%, pentru că Max 10 are de aproape două ori capacitatea lui E.

- **H18a (energie):** la 40% sarcină, Max 10 consumă cu cel puțin 25% mai puțin decât E\* pe `conv` și pe `code`, fără întârziere
  mai mare.
- **H18b (preț în energie):** la 40% sarcină, Max 10 consumă cu cel mult 2% mai mult decât Max 8, pe ambele urme.
- **H18c (vârfuri):** pe `code`, la 80% sarcină, întârzierea medie este cu cel puțin 25% mai mică decât la Max 8.
- **H18d (cost):** la cea mai mare sarcină `conv` pe care o duce fiecare cu o întârziere medie de cel mult 100 ms, Max 10 costă pe
  5 ani, pe unitatea de sarcină, cu cel puțin 5% mai puțin decât Max 8. Costul include cipul, serverul de 5000 $ și energia.

Prețurile cer toate modulele funcționale la livrare, ca la H17. Regula de alegere rezultă din tabel: la fiecare sarcină, cea mai
ieftină ediție care ține întârzierea medie sub 100 ms.

## Rezultatul iterației a cincisprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H18a, energie față de E\* la 40% | 25% pe ambele urme | 26,5% `conv`, 31,3% `code` | confirmată |
| H18b, energie față de Max 8 la 40% | cel mult +2% | -0,4% și -2,8% | confirmată |
| H18c, întârziere pe `code` la 80% | -25% | -18% (4,28 s la 3,50 s) | respinsă |
| H18d, cost pe sarcină la 100 ms | -5% | +1%; ambele duc 120% | respinsă |

- Explorare după aflarea rezultatului: cu pași de 5%, Max 10 duce 130% (98,6 ms) și costă cu 3,9% mai puțin pe unitatea de sarcină
  decât Max 8 la 120%. Verdictul nu s-ar schimba.
- Regula: Eco până la 60%, Max 8 între 80 și 120%, Max 10 pentru sarcină continuă la plafon.

# Iterația a șaisprezecea: decodorul în Verilog (fixată înainte de scrierea circuitului)

Circuit Union-Find distribuit: o unitate pentru fiecare măsurătoare, fereastră de 2d cicluri, un singur tip de eroare. Referința este
`sim/decoder.py`. Ținta este același FPGA ca la limitator, ECP5-25F. O fereastră trebuie terminată în timpul a d cicluri cuantice de
1,1 µs, deci 5,5 µs la d = 5.

- **H19a (corectitudine):** corecția anulează sindromul în toate cazurile, inclusiv pentru toate cele 4096 de sindroame la d = 3 cu 3
  cicluri; toate erorile simple la d = 3 și toate perechile de erori la d = 5 sunt corectate; grupurile crescute sunt identice cu cele
  din Python.
- **H19b (precizie):** la d = 5 și p = 1%, pe aceleași erori, numărul erorilor logice diferă cu cel mult 5% față de Python.
- **H19c (încape):** decodorul pentru d = 5 încape în ECP5-25F (24 288 LUT) și ajunge la cel puțin 100 MHz.
- **H19d (timp):** la d = 5 și p = 0,5%, 99,9% din ferestre se termină în 5,5 µs la frecvența obținută pe FPGA.
- **H19e (scalare):** numărul de LUT pe unitate crește cu cel mult 25% de la d = 3 la d = 7, deci costul total poate fi extrapolat.

Nu verific cei 14 W din articol: ei vin dintr-un ASIC publicat, cu altă arhitectură.

## Rezultatul iterației a șaisprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H19a, corectitudine | nicio abatere | 0 din 4096 sindroame, 74 erori simple, 63 903 perechi și 540 000 ferestre aleatoare | confirmată |
| H19b, erori logice la d = 5, p = 1% | ±5% față de Python | 3240 față de 3223 (+0,5%) | confirmată |
| H19c, încape la d = 5 | 24 288 LUT, 100 MHz | 9331 LUT, 107-114 MHz | confirmată |
| H19d, timp la d = 5, p = 0,5% | 99,9% în 5,5 µs | 149 de cicluri, 1,39 µs | confirmată |
| H19e, LUT pe unitate, d = 3 la d = 7 | cel mult +25% | 60,5 la 83,0 (+37%) | respinsă |

- LUT pe unitate sunt numărate după sinteză; 9331 este numărul de după plasare. Variantele d = 3 și d = 7 nu au fost plasate.
- La d = 25 forma distribuită ar cere 15 600 de unități pentru un tip de eroare, deci peste 1,2 milioane de LUT.
- Circuitul nu a rulat pe o placă și nu verifică cei 14 W.

# Iterația a șaptesprezecea: decodorul compact (fixată înainte de scrierea circuitului)

Același algoritm, dar un singur motor care parcurge pe rând doar vârfurile din grupuri, cu starea în memorie. Fereastra, zgomotul,
referința Python și FPGA-ul sunt cele de la H19. Timpul se numără de la ultima măsurătoare primită până la ultima corecție.

- **H20a (corectitudine):** aceleași verificări ca la H19a, tot fără nicio abatere.
- **H20b (mărime):** la d = 5 ocupă cel mult 1500 LUT după plasare, adică de cel puțin 6 ori mai puțin decât forma distribuită.
- **H20c (scalare):** numărul de LUT crește cu cel mult 25% de la d = 5 la d = 9.
- **H20d (timp pe FPGA):** la p = 0,5%, 99,9% din ferestre se termină în d cicluri de 1,1 µs la d = 5, 7 și 9, la frecvența obținută.
- **H20e (distanța 25):** la d = 25 și p = 0,5%, 99,9% din ferestre se termină în 27,5 µs la un ceas de 1 GHz. Ceasul este o ipoteză
  pentru un ASIC, aceeași ca la H8c; numărul de cicluri vine din simularea circuitului.

## Rezultatul iterației a șaptesprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H20a, corectitudine | nicio abatere | 0 abateri, inclusiv în 264 000 de ferestre aleatoare | confirmată |
| H20b, mărime la d = 5 | 1500 LUT | 1079 LUT (de 8,6 ori mai puțin decât forma distribuită) | confirmată |
| H20c, LUT de la d = 5 la d = 9 | cel mult +25% | 1079 la 1358 (+25,9%) | respinsă, la limită |
| H20d, timp pe FPGA | 99,9% în d x 1,1 µs | 8,8 / 15,1 / 26,2 µs față de 5,5 / 7,7 / 9,9 | respinsă |
| H20e, d = 25 la 1 GHz | 99,9% în 27,5 µs | 20 060 de cicluri, 20,1 µs; ajung 730 MHz | confirmată |

- Circuitul nu a fost modificat după primele rezultate de viteză; singura corectură a fost un index greșit, găsit la testul de
  corectitudine.
- La d = 25 fiecare motor cere 3,3 Mbit; pentru 1760 de motoare ies 5,8 Gbit. La d = 25 percentila 99,9% vine din 4000 de ferestre.

# Iterația a optsprezecea: memoria decodorului compact (fixată înainte de modificarea circuitului)

Măsurare pregătitoare, pe 3000 de ferestre la d = 25 și p = 0,5%: coada ajunge la cel mult 732 de poziții, lista muchiilor la 282,
iar vârfurile aprinse și ieșirile la 583, din 32 768 rezervate. Aleg 1024, 512 și 1024 de poziții. Memoriile pe vârf primesc adrese
fără goluri, iar un nod păstrează fie părintele, fie starea grupului. Dacă o listă se umple, circuitul se oprește fără nicio corecție și
anunță eșecul. Testele folosesc ferestre noi.

- **H21a (corectitudine):** nicio abatere față de Python la d = 3, 5 și 25 în ferestrele fără depășire.
- **H21b (memorie):** la d = 25, cel mult 500 kbit pe motor, față de 3310.
- **H21c (depășiri):** nicio depășire în 20 000 de ferestre la d = 25 și p = 0,5%.
- **H21d (viteză):** 99,9% din ferestre se termină tot în 27 500 de cicluri, iar ceasul pe FPGA la d = 9 scade cu cel mult 10% față de
  74 MHz.
- **H21e (arie):** cele 1760 de motoare pentru 880 de qubiți logici încap în cei 106 mm² din articol, la 5 nm: memorie la 32 Mibit/mm²
  (estimare WikiChip) și logică la 85 de milioane de tranzistori pe mm² (ipoteză).

## Rezultatul iterației a optsprezecea

| Ipoteză | Prag | Rezultat | Verdict |
|---|---|---|---|
| H21a, corectitudine | nicio abatere | 0 în 40 000 + 40 000 + 1000 de ferestre (d = 3, 5, 25) | confirmată |
| H21b, memorie la d = 25 | 500 kbit | 422 kbit în prima formă, 460 kbit în cea finală | confirmată |
| H21c, depășiri la p = 0,5% | 0 din 20 000 | 0 (cu 95% încredere, sub 0,015%) | confirmată |
| H21d, viteză | 27 500 de cicluri; ceas -10% | 20 204 de cicluri, dar 37 MHz față de 74 | respinsă (prima formă) |
| H21e, arie | 106 mm² | 25 mm² (24 memorie, 0,5 logică) | confirmată, ca estimare |

- După aflarea verdictului H21d, listele păstrează și adresa gata calculată: 71-74 MHz (-5% în cel mai rău caz), aceleași cicluri.
- O singură fereastră din 20 000 a avut 29 879 de cicluri, peste limita de 27 500 la 1 GHz.
- La p = 0,7%: 1 depășire din 2000 și 31 155 de cicluri la 99,9%. La p = 1%: 398 depășiri din 400.
- Modul cu memorie mică a schimbat puțin și sinteza circuitului de la H20: 1056 de LUT la d = 5, 1360 la d = 9 (+28,8%), 73-77 MHz.
  Verdictele H20 rămân aceleași; articolul folosește cifrele noi.

# Comparația versiunilor (descriptivă, fără ipoteză)

`sim/evolution.py` aplică aceeași metodă pentru E și VdoC-1 ... VdoC-5, la cererea autorului. Prima rulare a folosit din greșeală sarcina 8,0 în
loc de 0,4 pe urmele reale; cifrele acelea au fost aruncate. Fără avantajul procesului A14, VdoC-5 cere 313 W la debitul AI 4, față de
326 W la VdoC-4.
