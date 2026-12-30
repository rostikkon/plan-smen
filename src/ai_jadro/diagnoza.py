"""Něco navíc: vysvětlí, proč rozpis neexistuje, a najde pravidlo, které překáží."""
import time

from .hledani import hledej, prekazky
from .zadani import Zadani


class CasVyprsel(Exception):
    pass


def existuje_rozpis(zadani, sekund):
    """Vrátí 'ano', 'ne', nebo 'nevim', když nestačil čas."""
    if prekazky(zadani):
        return "ne"
    konec = time.monotonic() + sekund

    def kontrola():
        if time.monotonic() > konec:
            raise CasVyprsel

    try:
        return "ano" if next(hledej(zadani, [], kontrola), None) is not None else "ne"
    except CasVyprsel:
        return "nevim"


def zkus_bez_pravidel(zadani, sekund=2):
    """Postupně vynechá každé pravidlo a zjistí, jestli to pomůže."""
    pravidla = zadani.data.get("pravidla", [])
    for i, pravidlo in enumerate(zadani.pravidla):
        upravene = dict(zadani.data, pravidla=pravidla[:i] + pravidla[i + 1:])
        yield pravidlo.popis, existuje_rozpis(Zadani(upravene), sekund)


def varovani(zadani):
    """Kombinace, které jsou technicky možné, ale pro lékaře nebezpečné."""
    vsichni = set(zadani.lekari)
    texty = []
    pravidla = [p for p in zadani.data.get("pravidla", [])
                if set(p.get("lekari", vsichni)) == vsichni]
    if not any(p["typ"] == "max_sluzeb" and p.get("za") == "den" and p["pocet"] <= 1
               and "dny" not in p and "sluzba" not in p for p in pravidla):
        texty.append("lékař může mít denní i noční ve stejný den (24 hodin)")
    if not any(p["typ"] == "po_noci_volno" for p in pravidla):
        texty.append("po noční může následovat hned denní služba")
    return texty
