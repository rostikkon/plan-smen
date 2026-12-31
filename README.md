# Plánování směn v malé nemocnici

Školní projekt, předmět PV, SPŠE Ječná, 2026/2027.
Autor: Rostyslav Kononenko, rostyslav.kononenko7@gmail.com

Konzolová aplikace, která paralelně (více procesů) hledá přípustné rozpisy
denních a nočních služeb lékařů. Potřebuje Windows a Python 3.8+, žádné další knihovny.

## Spuštění

Dvojklikem na `bin\spustit.bat`, nebo ve složce projektu:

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

Podrobný popis včetně autorství částí je v [dokumentaci](doc/dokumentace.md).

## Testy

    py -m unittest discover -s test -v
