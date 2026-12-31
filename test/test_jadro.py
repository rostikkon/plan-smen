"""Testy výpočetního jádra (vytvořila AI). Spuštění: python -m unittest discover -s test"""
import json
import os
import sys
import tempfile
import time
import unittest
from itertools import combinations, product

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOREN, "src"))

from ai_jadro.diagnoza import varovani, zkus_bez_pravidel
from ai_jadro.hledani import hledej, prekazky, rozdel
from ai_jadro.rizeni import Rizeni
from ai_jadro.zadani import Zadani


def nacti(nazev, **zmeny):
    with open(os.path.join(KOREN, "konfigurace", nazev + ".json"), encoding="utf-8") as f:
        return Zadani(dict(json.load(f), **zmeny))


def vsechny(zadani):
    return list(hledej(zadani, [], lambda: None))


def otisk(rozpisy):
    return {tuple(tuple(sorted(s)) for s in r) for r in rozpisy}


def spocitej_vt2():
    """Nezávislý výpočet VT2 po dnech, bez použití jádra (dynamické programování)."""
    stavy = {("", 0, 0): 1}     # kdo měl noc, služby Davida, služby Evy -> počet
    for den in range(7):
        nove = {}
        for (po_noci, david, eva), pocet in stavy.items():
            for d, n in product("ABCDE", repeat=2):
                if d == n or d == po_noci or d == "C":
                    continue
                if den in (0, 2) and "A" in (d, n) or den >= 5 and "B" in (d, n):
                    continue
                klic = (n, david + (d + n).count("D"), eva + (d + n).count("E"))
                nove[klic] = nove.get(klic, 0) + pocet
        stavy = nove
    return sum(p for (_, david, eva), p in stavy.items() if david >= 2 and eva <= 3)


class TestHledani(unittest.TestCase):
    def test_vo1_ma_presne_ctyri_rozpisy(self):
        self.assertEqual(len(otisk(vsechny(nacti("VO1")))), 4)

    def test_vu3_na_dva_dny_proti_hrube_sile(self):
        zadani = nacti("VU3", dny=2)
        chirurgove = {"Adam", "Barbora", "Cyril", "Gabriela"}
        dvojice = list(combinations(zadani.lekari, 2))
        spravne = set()
        for r in product(dvojice, repeat=4):
            m = [set(s) for s in r]
            if (all(s & chirurgove for s in m) and not m[0] & m[1] and not m[2] & m[3]
                    and all("David" not in s or s & {"Adam", "Gabriela"} for s in m)
                    and not any({"Barbora", "Cyril"} <= s for s in m)
                    and "Eva" not in m[2] | m[3] and "Hana" not in m[1] | m[3]
                    and "Gabriela" not in m[1] & m[3]):
                spravne.add(tuple(tuple(sorted(s)) for s in r))
        nalezene = vsechny(zadani)
        self.assertEqual(len(nalezene), len(spravne))
        self.assertEqual(otisk(nalezene), spravne)

    def test_casti_se_neprekryvaji_a_nic_nechybi(self):
        zadani = nacti("VT2", dny=4)
        z_casti = [r for c in rozdel(zadani, 40) for r in hledej(zadani, c, lambda: None)]
        self.assertEqual(len(z_casti), len(otisk(z_casti)))
        self.assertEqual(otisk(z_casti), otisk(vsechny(zadani)))

    def test_o4v_rozpis_splnuje_pravidla(self):
        zadani = nacti("O4V")
        r = next(hledej(zadani, [], lambda: None))
        m = {(misto.den, misto.sluzba): set(s) for misto, s in zip(zadani.mista, r)}
        for d in range(28):
            den, noc = m[d, "den"], m[d, "noc"]
            self.assertEqual((len(den), len(noc)), (2 if d % 7 > 4 else 3, 2))
            self.assertFalse(den & noc)
            self.assertFalse(7 <= d < 14 and "Adam" in den | noc)
            self.assertFalse(d in (0, 7, 14) and "Barbora" in den | noc)
            self.assertFalse(d < 14 and "Cyril" in noc)
            self.assertFalse(d % 7 < 5 and ({"Eva", "Filip"} <= den or {"Eva", "Filip"} <= noc))
        self.assertLessEqual(sum("David" in s for s in r), 8)
        for d in range(25):
            self.assertFalse(all("Gabriela" in m[x, "den"] | m[x, "noc"] for x in range(d, d + 4)))
        for t in range(4):
            self.assertTrue(any("Hana" in m[t * 7 + d, "den"] for d in range(7)))


class TestDiagnoza(unittest.TestCase):
    def test_r5x_ukaze_patek_a_prekazejici_pravidlo(self):
        zadani = nacti("R5X")
        self.assertIn("den 5 (pa)", prekazky(zadani)[0])
        self.assertEqual([v for _, v in zkus_bez_pravidel(zadani)], ["ano", "ano", "ne"])

    def test_kapacita(self):
        pravidla = [{"typ": "max_sluzeb", "pocet": 1, "za": "den"},
                    {"typ": "max_sluzeb", "pocet": 4, "za": "tyden"}]
        self.assertIn("28 služeb", prekazky(nacti("R5X", pravidla=pravidla))[0])

    def test_varovani(self):
        self.assertEqual(len(varovani(nacti("VO1"))), 1)
        self.assertEqual(varovani(nacti("VT2")), [])


class TestChybneZadani(unittest.TestCase):
    def test_chyby_se_ohlasi(self):
        for zmena in ({"dny": 0}, {"dny": "7"}, {"neznamy": 1}, {"lekari": {}},
                      {"lekari": {"Adam": "chirurgie"}},
                      {"obsazeni": [{"sluzba": "den", "pocet": 1, "kvalifikace": "x"}]},
                      {"pravidla": [{"typ": "nic"}]},
                      {"pravidla": [{"typ": "nemuze", "lekari": ["Karel"]}]},
                      {"pravidla": [{"typ": "nemuze", "lekar": "Adam"}]},
                      {"pravidla": [{"typ": "nemuze", "lekari": ["Adam"], "dny": ["xx"]}]},
                      {"pravidla": [{"typ": "nemuze", "lekari": ["Adam"], "dny": ["5-9"]}]}):
            with self.subTest(zmena), self.assertRaises(ValueError):
                nacti("VO1", **zmena)


class TestRizeni(unittest.TestCase):
    def setUp(self):
        docasna = tempfile.TemporaryDirectory()
        self.addCleanup(docasna.cleanup)
        self.r = Rizeni(docasna.name)
        self.addCleanup(self.r.zastav)

    def pockej(self, sekund=120):
        self.r.vlakno.join(sekund)
        self.assertFalse(self.r.pocita())

    def test_vt2_paralelne_souhlasi_s_nezavislym_vypoctem(self):
        self.r.spust(nacti("VT2"), procesu=4)
        self.pockej()
        self.assertEqual(self.r.stav, "HOTOVO")
        self.assertEqual(self.r.prehled()["nalezeno"], spocitej_vt2())

    def test_limit_je_presny(self):
        self.r.spust(nacti("VU3"), "LIMIT", 10, procesu=4)
        self.pockej()
        self.assertEqual((self.r.stav, len(otisk(self.r.rozpisy))), ("LIMIT", 10))

    def test_limit_vetsi_nez_pocet_reseni(self):
        self.r.spust(nacti("VO1"), "LIMIT", 10, procesu=2)
        self.pockej()
        self.assertEqual((self.r.stav, len(self.r.rozpisy)), ("HOTOVO", 4))

    def test_timeout(self):
        self.r.spust(nacti("VU3"), "TIMEOUT", 2, procesu=2)
        self.pockej(10)
        self.assertEqual(self.r.stav, "TIMEOUT")

    def test_pauza_pokracovani_zastaveni(self):
        self.r.spust(nacti("VU3"), procesu=2)
        time.sleep(2)
        self.r.pauza()
        time.sleep(1)
        kroky = [p["kroky"] for p in self.r.prehled()["pracovnici"]]
        time.sleep(0.5)
        self.assertEqual(kroky, [p["kroky"] for p in self.r.prehled()["pracovnici"]])
        self.r.pokracuj()
        time.sleep(1)
        self.assertGreater(self.r.prehled()["pracovnici"][0]["kroky"], kroky[0])
        self.r.pauza()
        self.r.zastav()     # musí jít zastavit i z pauzy
        self.assertEqual(self.r.stav, "ZASTAVENO")
        self.assertFalse(any(p.is_alive() for p in self.r.procesy))

    def test_zabity_pracovnik(self):
        self.r.spust(nacti("VU3"), procesu=2)
        time.sleep(1)
        self.r.procesy[0].kill()
        self.pockej(10)
        self.assertEqual(self.r.stav, "CHYBA")

    def test_pracovnik_zemre_se_zamkem(self):
        self.r.spust(nacti("VU3"), procesu=2)
        time.sleep(1)
        # zámek nikdo neuvolní, stejně jako kdyby ho držel mrtvý proces
        self.r.spojeni.nalezeno.get_lock().acquire()
        self.r.procesy[0].kill()
        self.r.vlakno.join(10)
        stav = self.r.stav
        self.r.spojeni.nalezeno.get_lock().release()
        self.assertEqual(stav, "CHYBA")


if __name__ == "__main__":
    unittest.main()
