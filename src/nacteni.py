"""nacteni.py - čtení JSON souborů"""
import json
from ai_jadro.zadani import Zadani


def nacti_json(cesta):
    try:
        with open(cesta, encoding="utf-8") as soubor:
            return json.load(soubor)
    except FileNotFoundError:
        raise ValueError(f"Soubor {cesta} neexistuje.")
    except json.JSONDecodeError as chyba:
        raise ValueError(f"Soubor {cesta} ma chybu na radku {chyba.lineno}.")


def nacti_zadani(cesta):
    return Zadani(nacti_json(cesta))
