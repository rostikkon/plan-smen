# Plánování směn v malé nemocnici

Školní projekt, předmět PV, SPŠE Ječná, 2026/2027.
Autor: Rostyslav Kononenko, rostyslav.kononenko7@gmail.com

Konzolová aplikace, která paralelně (více procesů) hledá přípustné rozpisy
denních a nočních služeb lékařů. Potřebuje Windows a Python 3.8+, žádné další knihovny.

## Spuštění

Ve složce projektu:

    py src\hlavni.py

V `nastaveni.json` se volí soubor se zadáním, režim, jeho hodnota a počet procesů:

| Režim | Hodnota | Význam |
|---|---|---|
| `BEZ OMEZENI` | 0 | najde všechny rozpisy |
| `LIMIT` | počet | skončí po nalezení daného počtu rozpisů |
| `TIMEOUT` | sekundy | skončí po uplynutí času, pauza se nepočítá |

## Příkazy

| Příkaz | Co udělá |
|---|---|
| `start` | načte nastavení a spustí výpočet |
| `stav` | ukáže průběh a činnost jednotlivých procesů |
| `pauza`, `pokracovat` (nebo `resume`) | pozastaví a obnoví výpočet |
| `restart` | znovu načte nastavení a začne od začátku |
| `export` | uloží nalezené rozpisy do `rozpis.html` |
| `diagnoza` | zkusí vynechat jednotlivá pravidla a ukáže, které překáží |
| `historie` | vypíše předchozí běhy a pozná přerušené |
| `konec` | ukončí výpočet i program |

Záznamy procesů a nalezené rozpisy jsou ve složce `vystup`.

## Autorství

| Část | Kdo ji vytvořil |
|---|---|
| `src/hlavni.py`, `src/menu.py`, `src/nacteni.py`, `src/export.py`, `nastaveni.json` | Rostyslav Kononenko, postup a kontrola: AI (Claude) |
| `src/ai_jadro/`, `test/test_jadro.py` | AI (Claude) podle mého zadání |
| `konfigurace/`, `README.md` | AI (Claude), ukázky ze zadání přepsané do JSON |

## Testy

    py -m unittest discover -s test -v
