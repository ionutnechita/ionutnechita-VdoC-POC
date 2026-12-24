# VdoC: Dispozitiv vibrant pe un Cip / Vibrant Device on a Chip

Articol (română și engleză) și simulator pentru un SoC hibrid cu 8 straturi
circulare, care se adaptează la sarcină și la mediu sub un plafon absolut de 800 W.

*Paper (Romanian and English) and simulator for a hybrid SoC with 8 circular
layers that adapts to workload and environment under an absolute 800 W limit.*

| Cale | Conținut |
|---|---|
| `VdoC-paper.pdf`, `VdoC-paper-en.pdf` | articolul compilat, în română și engleză |
| `paper.tex`, `sections/` | sursa în română |
| `paper-en.tex`, `sections/en/` | sursa în engleză |
| `preamble.tex`, `paper.bib` | preambul și bibliografie comune |
| `sim/model.py`, `sim/transient.py` | VdoC-1 și limitatorul de putere |
| `sim/v2.py`, `sim/lifetime.py` | VdoC-2, VdoC-3 și îmbătrânirea pe 15 ani |
| `sim/traces.py`, `sim/cost.py`, `sim/run_v3.py` | sarcini reale, randament și cost |
| `sim/layers.py` | stratul molecular (scurgeri) și stratul cuantic (latențe) |
| `sim/decoder.py`, `sim/run_v5.py` | decodorul Union-Find pentru codul de suprafață |
| `sim/run_v6.py` | VdoC-4: configurația integrată, edițiile Eco și Max |
| `sim/run_v7.py` | AI și dovezi ZK simultan |
| `sim/classic.py` | calculul clasic și ediția Universal |
| `sim/vdoc5.py` | VdoC-5, proiecția pentru 2029 |
| `sim/memory.py` | memoria 3D pentru VdoC-5 |
| `sim/cost5.py` | costul lui VdoC-5 |
| `sim/continuous.py` | funcționarea continuă la 740 W și îmbătrânirea la sarcină plină |
| `sim/spares.py` | module AI de rezervă la VdoC-4 Max |
| `sim/editions.py` | Eco, Max cu 8 și Max cu 10 module pe urmele reale |
| `rtl/` | limitatorul de putere și decodorul cuantic în Verilog, bancurile de test și proprietățile formale |
| `sim/rtl.py` | verificarea limitatorului |
| `sim/evolution.py` | VdoC-1 ... VdoC-5, comparate cu aceeași metodă |
| `sim/rtl_decoder.py`, `sim/rtl_compact.py`, `sim/rtl_memory.py` | verificarea decodoarelor cuantice în Verilog: distribuit, compact și cu memorie mică |
| `data/` | urmele Azure LLM 2023, agregate la 250 ms (vezi mai jos) |
| `docs/ipoteze.md` | ipotezele, fixate înainte de rulare, și verdictele |
| `results/` | CSV-uri și tabele LaTeX generate de simulator |

## Comenzi

Simulatorul cere doar Python 3.10+, fără pachete suplimentare. Excepție: modulele `sim.rtl*` cer
[OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) în `PATH`; fără el, testul circuitului este sărit.

```bash
python3 -m sim.run demo                        # exemplu scurt în terminal
python3 -m sim.run                             # VdoC-1 și limitatorul
python3 -m sim.run_v2                          # VdoC-3: energie, debit, longevitate
python3 -m sim.run_v3                          # sarcini reale și cost
python3 -m sim.layers                          # straturile 2 și 3 (1-3 minute)
python3 -m sim.run_v5                          # decodorul cuantic
python3 -m sim.run_v6                          # VdoC-4 (circa 1,5 minute)
python3 -m sim.run_v7                          # AI și ZK simultan
python3 -m sim.classic                         # calcul clasic
python3 -m sim.vdoc5                           # VdoC-5
python3 -m sim.memory                          # memoria 3D
python3 -m sim.cost5                           # costul lui VdoC-5
python3 -m sim.continuous                      # 740 W continuu
python3 -m sim.spares                          # module AI de rezervă
python3 -m sim.editions                        # edițiile pe urme reale (circa 1,5 minute)
python3 -m sim.rtl                             # limitatorul; cere OSS CAD Suite în PATH
python3 -m sim.rtl_decoder                     # decodorul; cere și un compilator C++ (până la 9 minute)
python3 -m sim.rtl_compact                     # decodorul compact (sub un minut)
python3 -m sim.evolution                       # tabelul VdoC-1 ... VdoC-5 (sub un minut)
python3 -m sim.rtl_memory                      # decodorul compact cu memorie mică (sub un minut)
python3 -m unittest sim.test_sim sim.test_v2 sim.test_v3 sim.test_layers sim.test_decoder sim.test_v6 sim.test_v7 sim.test_classic sim.test_vdoc5 sim.test_memory sim.test_cost5 sim.test_continuous sim.test_spares sim.test_editions sim.test_evolution sim.test_rtl sim.test_rtl_decoder   # teste
tectonic paper.tex && tectonic paper-en.tex    # compilează articolele
```

Parametrii sunt ipoteze de proiectare, nu măsurători pe siliciu.

## Date externe

`data/azure_*.csv` sunt derivate din [Azure LLM inference trace 2023](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md)
(licență CC-BY 4.0), publicat cu articolul Splitwise (Patel et al., ISCA 2024).
Modificări: cererile au fost agregate la 250 ms cu `sim/traces.py`.
