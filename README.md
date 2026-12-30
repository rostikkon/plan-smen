# Plánování směn v malé nemocnici

Školní projekt, předmět PV, SPŠE Ječná, 2026/2027.
Autor: Rostyslav Kononenko, rostyslav.kononenko7@gmail.com

Konzolová aplikace, která paralelně (více procesů) hledá přípustné rozpisy
denních a nočních služeb lékařů. Potřebuje jen Python 3.8+ bez dalších knihoven.

## Autorství

| Část | Kdo ji vytvořil |
|---|---|
| `src/ai_jadro/`, `test/test_jadro.py` | AI (Claude) podle mého zadání |
| `konfigurace/` | AI (Claude), přepis ukázek ze zadání do JSON |

## Stav

Hotové je výpočetní jádro. Chybí načítání, menu a export.

## Testy

    py -m unittest discover -s test -v
