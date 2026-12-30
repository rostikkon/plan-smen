"""Výpočetní pracovník = samostatný proces."""
import multiprocessing as mp
import os
import signal
import traceback

from .hledani import hledej
from .zaznam import Zaznam

KROKU_MEZI_KONTROLAMI = 200


class Konec(Exception):
    """Přišel pokyn k ukončení."""


def pracuj(cislo, zadani, limit, ulozit, spojeni, slozka):
    signal.signal(signal.SIGINT, signal.SIG_IGN)    # Ctrl+C řeší hlavní proces
    s = spojeni
    zaznam = Zaznam(os.path.join(slozka, f"pracovnik_{cislo + 1}.log"))
    zaznam.zapis("START")
    rodic = mp.parent_process()

    def kontrola():
        s.kroky[cislo] += 1     # do své buňky píše jen tento proces, zámek netřeba
        if s.kroky[cislo] % KROKU_MEZI_KONTROLAMI:
            return
        if not s.bezi.is_set():
            zaznam.zapis("PAUZA")
            while not s.bezi.wait(1) and rodic.is_alive():
                pass
            zaznam.zapis("POKRACUJE")
        if s.stop.is_set() or not rodic.is_alive():
            raise Konec

    def zapocitej(rozpis):
        # zjištění počtu a přičtení musí být nedělitelné, jinak by LIMIT nevyšel přesně
        with s.nalezeno.get_lock():
            if limit and s.nalezeno.value >= limit:
                raise Konec
            s.nalezeno.value += 1
            poradi = s.nalezeno.value
        s.rozpisy[cislo] += 1
        if poradi <= ulozit:
            s.vysledky.put(("rozpis", cislo, rozpis))
        if poradi == limit:
            s.stop.set()
            raise Konec

    vysledek = "hotovo"
    try:
        for cast, zacatek in iter(s.ukoly.get, None):   # None = fronta je prázdná
            s.cast[cislo] = cast + 1
            zaznam.zapis(f"CAST {cast + 1} zacatek")
            for rozpis in hledej(zadani, zacatek, kontrola):
                zapocitej(rozpis)
            zaznam.zapis(f"CAST {cast + 1} hotova, celkem nalezeno {s.rozpisy[cislo]}")
            s.vysledky.put(("cast", cislo, cast))
            if s.stop.is_set():
                raise Konec
    except Konec:
        vysledek = "zastaveno"
    except Exception:
        vysledek = "chyba"
        zaznam.zapis("CHYBA " + traceback.format_exc())
    s.cast[cislo] = 0
    zaznam.zapis(f"KONEC {vysledek}, kroku {s.kroky[cislo]}, rozpisu {s.rozpisy[cislo]}")
    zaznam.zavri()
    s.vysledky.put(("konec", cislo, vysledek))
