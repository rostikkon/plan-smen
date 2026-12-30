"""Pravidla plánování. Každý typ pravidla je jedna třída (návrhový vzor Strategy).

Rozpis je seznam skupin lékařů ve stejném pořadí jako zadani.mista.
Nové pravidlo = nová třída + řádek ve slovníku TYPY.
"""
import json

from . import zadani as z


class Pravidlo:
    povinne = ("typ",)
    volitelne = ("lekari", "dny", "sluzba")

    def __init__(self, data, zadani):
        self.popis = json.dumps(data, ensure_ascii=False)
        z.zkontroluj_klice(data, self.povinne, self.volitelne, f"pravidlo {self.popis}")
        self.zadani = zadani
        self.lekari = self._jmena(data.get("lekari", list(zadani.lekari)))
        self.sluzba = data.get("sluzba")
        if self.sluzba not in (None,) + z.SLUZBY:
            raise ValueError(f"pravidlo {self.popis}: služba musí být den nebo noc")
        dny = zadani.rozbal_dny(data.get("dny"))
        # místa v rozpisu, kterých se pravidlo týká
        self.mista = {i for i, m in enumerate(zadani.mista)
                      if m.den in dny and self.sluzba in (None, m.sluzba)}
        if "pocet" in data:
            self.pocet = z.cele_cislo(data["pocet"], 0, f"pravidlo {self.popis}, pocet")

    def _jmena(self, jmena):
        if not isinstance(jmena, list):
            raise ValueError(f"pravidlo {self.popis}: jména musí být v seznamu [...]")
        for jmeno in jmena:
            if jmeno not in self.zadani.lekari:
                raise ValueError(f"pravidlo {self.popis}: neznámý lékař '{jmeno}'")
        return set(jmena)

    def lekar_smi(self, lekar, pozice, rozpis):
        """Smí lékař nastoupit na místo číslo pozice?"""
        return True

    def skupina_smi(self, skupina, pozice):
        """Smí tito lékaři sloužit spolu?"""
        return True

    def lze_dokoncit(self, rozpis):
        """Dá se pravidlo ještě splnit ve zbytku období?"""
        return True

    def prednost(self, lekar, pozice, rozpis):
        """Záporné číslo = lékaře zkusit dřív."""
        return 0

    def strop(self, lekar, volna):
        """Kolik služeb může lékař na volných místech nejvýš mít."""
        return len(volna)


class Nemuze(Pravidlo):
    povinne = ("typ", "lekari")
    volitelne = ("dny", "sluzba")

    def lekar_smi(self, lekar, pozice, rozpis):
        return lekar not in self.lekari or pozice not in self.mista


class Pocitane(Pravidlo):
    """Společný základ pro minimum a maximum služeb za den, týden nebo období."""
    povinne = ("typ", "pocet")
    volitelne = ("lekari", "dny", "sluzba", "za")

    def __init__(self, data, zadani):
        super().__init__(data, zadani)
        za = data.get("za", "obdobi")
        if za not in ("den", "tyden", "obdobi"):
            raise ValueError(f"pravidlo {self.popis}: 'za' je den, tyden nebo obdobi")
        okna = {}
        for i in sorted(self.mista):
            den = zadani.mista[i].den
            klic = {"den": den, "tyden": (den + zadani.posun) // 7, "obdobi": 0}[za]
            okna.setdefault(klic, []).append(i)
        self.okna = list(okna.values())
        self.okno_mista = {i: okno for okno in self.okna for i in okno}

    @staticmethod
    def odslouzeno(lekar, okno, rozpis):
        return sum(1 for i in okno if i < len(rozpis) and lekar in rozpis[i])


class MaxSluzeb(Pocitane):
    def lekar_smi(self, lekar, pozice, rozpis):
        if lekar not in self.lekari or pozice not in self.mista:
            return True
        return self.odslouzeno(lekar, self.okno_mista[pozice], rozpis) < self.pocet

    def strop(self, lekar, volna):
        if lekar not in self.lekari:
            return len(volna)
        v_oknech = sum(min(self.pocet, len(volna & set(okno))) for okno in self.okna)
        return v_oknech + len(volna - self.mista)


class MinSluzeb(Pocitane):
    def lze_dokoncit(self, rozpis):
        if self.pocet and not self.okna:
            return False
        for lekar in self.lekari:
            volna = self.zadani.dostupnost[lekar]
            for okno in self.okna:
                zbyva = sum(1 for i in okno if i >= len(rozpis) and i in volna)
                if self.odslouzeno(lekar, okno, rozpis) + zbyva < self.pocet:
                    return False
        return True

    def prednost(self, lekar, pozice, rozpis):
        if lekar not in self.lekari or pozice not in self.mista:
            return 0
        chybi = self.pocet - self.odslouzeno(lekar, self.okno_mista[pozice], rozpis)
        return -max(chybi, 0)


class MaxZaSebou(Pravidlo):
    """Nejvýš tolik dnů (nebo nocí) po sobě."""
    povinne = ("typ", "pocet")
    volitelne = ("lekari", "sluzba")

    def lekar_smi(self, lekar, pozice, rozpis):
        if lekar not in self.lekari or pozice not in self.mista:
            return True
        den = self.zadani.mista[pozice].den
        return not all(self._slouzil(lekar, den - k, rozpis)
                       for k in range(1, self.pocet + 1))

    def _slouzil(self, lekar, den, rozpis):
        sluzby = [self.sluzba] if self.sluzba else z.SLUZBY
        mista = [self.zadani.index.get((den, s)) for s in sluzby]
        return any(i is not None and i < len(rozpis) and lekar in rozpis[i] for i in mista)


class PoNociVolno(Pravidlo):
    """Po noční nesmí lékař další den na denní."""
    volitelne = ("lekari",)

    def lekar_smi(self, lekar, pozice, rozpis):
        misto = self.zadani.mista[pozice]
        noc = self.zadani.index.get((misto.den - 1, "noc"))
        if lekar not in self.lekari or misto.sluzba != "den" or noc is None:
            return True
        return noc >= len(rozpis) or lekar not in rozpis[noc]


class NesmiSpolu(Pravidlo):
    povinne = ("typ", "lekari")
    volitelne = ("dny", "sluzba")

    def skupina_smi(self, skupina, pozice):
        return pozice not in self.mista or len(self.lekari.intersection(skupina)) < 2


class JenS(Pravidlo):
    """Lékař slouží jen tehdy, když je s ním někdo ze seznamu 's'."""
    povinne = ("typ", "lekari", "s")
    volitelne = ("dny", "sluzba")

    def __init__(self, data, zadani):
        super().__init__(data, zadani)
        self.partneri = self._jmena(data["s"])

    def skupina_smi(self, skupina, pozice):
        if pozice not in self.mista or not self.lekari.intersection(skupina):
            return True
        return bool(self.partneri.intersection(skupina))


class Preferuje(Pravidlo):
    """Nezávazné přání: nic nezakazuje, jen mění pořadí zkoušení."""
    povinne = ("typ", "lekari")
    volitelne = ("dny", "sluzba")

    def prednost(self, lekar, pozice, rozpis):
        return -1 if lekar in self.lekari and pozice in self.mista else 0


TYPY = {
    "nemuze": Nemuze,
    "max_sluzeb": MaxSluzeb,
    "min_sluzeb": MinSluzeb,
    "max_za_sebou": MaxZaSebou,
    "po_noci_volno": PoNociVolno,
    "nesmi_spolu": NesmiSpolu,
    "jen_s": JenS,
    "preferuje": Preferuje,
}


def vytvor(data, zadani):
    typ = data.get("typ") if isinstance(data, dict) else None
    if typ not in TYPY:
        raise ValueError(f"neznámý typ pravidla '{typ}', použij: {', '.join(TYPY)}")
    return TYPY[typ](data, zadani)
