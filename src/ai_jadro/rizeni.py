"""Řízení výpočtu: spouští pracovníky, rozdává práci a sbírá výsledky."""
import json
import multiprocessing as mp
import os
import queue
import re
import threading
import time
from datetime import datetime

from .hledani import prekazky, rozdel
from .pracovnik import pracuj
from .zaznam import Zaznam

REZIMY = ("BEZ OMEZENI", "LIMIT", "TIMEOUT")
CASTI_NA_PROCES = 50    # víc částí = rovnoměrnější vytížení procesů


class Spojeni:
    """Všechno, co procesy sdílejí."""

    def __init__(self, procesu):
        self.ukoly = mp.Queue()
        self.vysledky = mp.Queue(maxsize=1000)  # plná fronta pracovníky přibrzdí
        self.bezi = mp.Event()      # nastaveno = počítej, shozeno = pauza
        self.stop = mp.Event()
        self.nalezeno = mp.Value("q", 0)
        # každý pracovník má svou buňku
        self.kroky = mp.Array("q", procesu, lock=False)
        self.rozpisy = mp.Array("q", procesu, lock=False)
        self.cast = mp.Array("q", procesu, lock=False)
        self.ukoly.cancel_join_thread()     # nedodané úkoly nesmí zdržet ukončení


class Rizeni:
    def __init__(self, slozka="vystup"):
        self.slozka = slozka
        self.stav = "PRIPRAVENO"
        self.duvody = []
        self.rozpisy = []
        self.procesy = []
        self.vlakno = None
        self.spojeni = None
        self.cas = 0.0
        self.casti = 0
        self.hotove_casti = 0
        self.beh = None
        self.zadani = None

    def pocita(self):
        return self.vlakno is not None and self.vlakno.is_alive()

    def spust(self, zadani, rezim="BEZ OMEZENI", hodnota=0, procesu=None, ulozit=1000):
        if self.pocita():
            raise RuntimeError("výpočet už běží")
        if rezim not in REZIMY:
            raise ValueError(f"režim musí být jeden z: {', '.join(REZIMY)}")
        if type(hodnota) not in (int, float):
            raise ValueError("hodnota režimu musí být číslo")
        if rezim == "LIMIT" and hodnota < 1 or rezim == "TIMEOUT" and hodnota <= 0:
            raise ValueError(f"režim {rezim} potřebuje kladnou hodnotu")
        procesu = procesu or os.cpu_count() or 1
        if type(procesu) is not int or procesu < 1:
            raise ValueError("počet procesů musí být celé číslo alespoň 1")
        self.limit = int(hodnota) if rezim == "LIMIT" else 0
        self.timeout = hodnota if rezim == "TIMEOUT" else 0
        self.zadani = zadani
        self.rozpisy, self.procesy = [], []
        self.cas, self.hotove_casti = 0.0, 0
        self.spojeni = Spojeni(procesu)

        nazev = re.sub(r"\W+", "_", zadani.nazev)
        self.beh = os.path.join(
            self.slozka, datetime.now().strftime("%Y%m%d_%H%M%S_%f_") + nazev)
        os.makedirs(self.beh)
        with open(os.path.join(self.beh, "zadani.json"), "w", encoding="utf-8") as soubor:
            json.dump(zadani.data, soubor, ensure_ascii=False, indent=2)
        self.zaznam = Zaznam(os.path.join(self.beh, "rizeni.log"))
        self.zaznam.zapis(f"START rezim={rezim} hodnota={hodnota} procesu={procesu}")

        self.duvody = prekazky(zadani)
        casti = [] if self.duvody else rozdel(zadani, procesu * CASTI_NA_PROCES)
        self.casti = len(casti)
        if not casti:
            self._uzavri("NEMA RESENI")
            return
        for ukol in enumerate(casti):
            self.spojeni.ukoly.put(ukol)
        for _ in range(procesu):
            self.spojeni.ukoly.put(None)

        self.spojeni.bezi.set()
        self.stav = "POCITA"
        ulozit = self.limit or ulozit
        for cislo in range(procesu):
            proces = mp.Process(target=pracuj, daemon=True, args=(
                cislo, zadani, self.limit, ulozit, self.spojeni, self.beh))
            proces.start()
            self.procesy.append(proces)
        # sbírání běží ve vlákně, aby menu mohlo pořád reagovat
        self.vlakno = threading.Thread(target=self._sbirej, daemon=True)
        self.vlakno.start()

    def pauza(self):
        if self.pocita() and self.stav == "POCITA":
            self.spojeni.bezi.clear()
            self.stav = "PAUZA"
            self.zaznam.zapis("PAUZA")

    def pokracuj(self):
        if self.pocita() and self.stav == "PAUZA":
            self.stav = "POCITA"
            self.zaznam.zapis("RESUME")
            self.spojeni.bezi.set()

    def zastav(self):
        if not self.pocita():
            return
        self.spojeni.stop.set()
        self.spojeni.bezi.set()     # vzbudí pozastavené, aby si stopu všimli
        self.vlakno.join(3)
        if self.vlakno.is_alive():  # někdo nereaguje, ukončíme ho natvrdo
            for proces in self.procesy:
                proces.terminate()
            self.vlakno.join(3)

    def nalezeno(self):
        # čteme bez zámku: kdyby ho držel mrtvý proces, čekali bychom navždy
        return self.spojeni.nalezeno.get_obj().value if self.spojeni else 0

    def prehled(self):
        """Údaje pro zobrazení stavu."""
        s = self.spojeni
        pracovnici = [
            {"cislo": i + 1, "pid": p.pid, "zije": p.is_alive(), "cast": s.cast[i],
             "kroky": s.kroky[i], "rozpisy": s.rozpisy[i]}
            for i, p in enumerate(self.procesy)]
        return {"stav": self.stav, "cas": self.cas, "casti": self.casti,
                "hotove_casti": self.hotove_casti, "duvody": self.duvody,
                "nalezeno": self.nalezeno(), "ulozeno": len(self.rozpisy),
                "slozka": self.beh, "pracovnici": pracovnici}

    def _sbirej(self):
        s = self.spojeni
        aktivni = set(range(len(self.procesy)))
        vysledky = set()
        cas_vyprsel = False
        naposledy = time.monotonic()
        with open(os.path.join(self.beh, "rozpisy.jsonl"), "w", encoding="utf-8") as soubor:
            while aktivni:
                try:
                    druh, cislo, obsah = s.vysledky.get(timeout=0.1)
                except queue.Empty:
                    druh = None
                ted = time.monotonic()
                if self.stav != "PAUZA":    # pauza se do času nepočítá
                    self.cas += ted - naposledy
                naposledy = ted
                if self.timeout and self.cas >= self.timeout and not cas_vyprsel:
                    cas_vyprsel = True
                    s.stop.set()

                if druh == "rozpis":
                    self.rozpisy.append(obsah)
                    soubor.write(json.dumps(obsah, ensure_ascii=False) + "\n")
                    soubor.flush()
                elif druh == "cast":
                    self.hotove_casti += 1
                elif druh == "konec":
                    aktivni.discard(cislo)
                    vysledky.add(obsah)
                    if obsah == "chyba":
                        s.stop.set()
                elif any(self.procesy[i].exitcode for i in aktivni):
                    # proces někdo zabil; mohl držet zámek, proto končí všichni
                    vysledky.add("chyba")
                    for proces in self.procesy:
                        proces.terminate()
                    break
        for proces in self.procesy:
            proces.join(2)
        if "chyba" in vysledky:
            self._uzavri("CHYBA")
        elif self.hotove_casti == self.casti:
            self._uzavri("HOTOVO" if self.nalezeno() else "NEMA RESENI")
        elif self.limit and self.nalezeno() >= self.limit:
            self._uzavri("LIMIT")
        elif cas_vyprsel:
            self._uzavri("TIMEOUT")
        else:
            self._uzavri("ZASTAVENO")

    def _uzavri(self, stav):
        self.zaznam.zapis(f"KONEC {stav}, nalezeno {self.nalezeno()}, "
                          f"casti {self.hotove_casti}/{self.casti}, cas {self.cas:.1f} s")
        self.zaznam.zavri()
        self.stav = stav
