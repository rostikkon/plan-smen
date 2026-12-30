"""Převod konfigurace (slovník z JSON) na objekt, se kterým pracuje výpočet."""
from collections import namedtuple

from . import pravidla

SLUZBY = ("den", "noc")
DNY = ("po", "ut", "st", "ct", "pa", "so", "ne")

# jedno místo v rozpisu = jedna služba v jednom dni
Misto = namedtuple("Misto", "den sluzba pocet kvalifikace")


def zkontroluj_klice(data, povinne, volitelne, kde):
    """Překlep v konfiguraci se nesmí tiše ignorovat."""
    if not isinstance(data, dict):
        raise ValueError(f"{kde}: očekávám objekt {{...}}")
    for klic in povinne:
        if klic not in data:
            raise ValueError(f"{kde}: chybí '{klic}'")
    for klic in data:
        if klic not in povinne and klic not in volitelne:
            raise ValueError(f"{kde}: neznámý klíč '{klic}'")


def cele_cislo(hodnota, nejmene, kde):
    if type(hodnota) is not int or hodnota < nejmene:
        raise ValueError(f"{kde}: musí být celé číslo alespoň {nejmene}")
    return hodnota


class Zadani:
    def __init__(self, data):
        zkontroluj_klice(data, ("dny", "lekari", "obsazeni"),
                         ("nazev", "prvni_den", "pravidla"), "zadání")
        self.data = data
        self.nazev = str(data.get("nazev", "bez nazvu"))
        self.pocet_dni = cele_cislo(data["dny"], 1, "dny")
        prvni = data.get("prvni_den", "po")
        if prvni not in DNY:
            raise ValueError(f"prvni_den: neznámý den '{prvni}'")
        self.posun = DNY.index(prvni)
        self.lekari = data["lekari"]    # jméno -> seznam kvalifikací
        if not isinstance(self.lekari, dict) or not self.lekari:
            raise ValueError("lekari: očekávám {\"jméno\": [kvalifikace]}")
        for jmeno, kvalifikace in self.lekari.items():
            if not isinstance(kvalifikace, list):
                raise ValueError(f"lekari, {jmeno}: kvalifikace musí být seznam [...]")

        self.mista = self._vytvor_mista(data["obsazeni"])
        self.index = {(m.den, m.sluzba): i for i, m in enumerate(self.mista)}
        self.pravidla = [pravidla.vytvor(p, self) for p in data.get("pravidla", [])]
        # kam může lékař nastoupit, když ještě nikdo nemá žádnou službu
        self.dostupnost = {
            lekar: {i for i in range(len(self.mista))
                    if all(p.lekar_smi(lekar, i, []) for p in self.pravidla)}
            for lekar in self.lekari}

    def _vytvor_mista(self, obsazeni):
        mista = {}
        for cislo, radek in enumerate(obsazeni, 1):
            kde = f"obsazeni č. {cislo}"
            zkontroluj_klice(radek, ("sluzba", "pocet"), ("dny", "kvalifikace"), kde)
            if radek["sluzba"] not in SLUZBY:
                raise ValueError(f"{kde}: služba musí být den nebo noc")
            pocet = cele_cislo(radek["pocet"], 0, f"{kde}, pocet")
            kvalifikace = radek.get("kvalifikace", {})
            if not isinstance(kvalifikace, dict):
                raise ValueError(f"{kde}: kvalifikace zapiš jako {{\"název\": počet}}")
            for nazev, kolik in kvalifikace.items():
                cele_cislo(kolik, 0, f"{kde}, kvalifikace {nazev}")
            # pozdější řádek přepíše dřívější, takže jde zapsat výjimku
            for den in self.rozbal_dny(radek.get("dny")):
                mista[den, radek["sluzba"]] = Misto(
                    den, radek["sluzba"], pocet, kvalifikace)
        return [mista[klic] for klic in sorted(mista)]

    def den_v_tydnu(self, den):
        return DNY[(den + self.posun) % 7]

    def rozbal_dny(self, vyber):
        """['po', 8, '10-14', 'vikend'] -> množina dnů číslovaných od nuly."""
        vsechny = range(self.pocet_dni)
        if vyber is None:
            return set(vsechny)
        if not isinstance(vyber, list):
            raise ValueError("dny: očekávám seznam, například [\"po\", \"st\"]")
        dny = set()
        for cast in vyber:
            if cast in DNY:
                dny |= {d for d in vsechny if self.den_v_tydnu(d) == cast}
            elif cast in ("vikend", "vsedni"):
                dny |= {d for d in vsechny
                        if (self.den_v_tydnu(d) in ("so", "ne")) == (cast == "vikend")}
            else:
                od, _, do = str(cast).partition("-")
                if not od.isdigit() or not (do or od).isdigit():
                    raise ValueError(f"neznámý den '{cast}'")
                if not 1 <= int(od) <= int(do or od) <= self.pocet_dni:
                    raise ValueError(f"den '{cast}' je mimo období 1-{self.pocet_dni}")
                dny |= set(range(int(od) - 1, int(do or od)))
        return dny
