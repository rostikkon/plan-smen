"""Hledání přípustných rozpisů (backtracking) a rozdělení práce na části."""
from itertools import combinations


def skupiny(zadani, rozpis):
    """Všechny skupiny lékařů, které smí obsadit další místo v rozpisu."""
    pozice = len(rozpis)
    misto = zadani.mista[pozice]
    volni = [lekar for lekar in zadani.lekari
             if all(p.lekar_smi(lekar, pozice, rozpis) for p in zadani.pravidla)]

    # kdo má málo služeb, jde na řadu dřív - rozpis je vyrovnanější
    def poradi(lekar):
        odslouzeno = sum(lekar in skupina for skupina in rozpis)
        return odslouzeno + sum(p.prednost(lekar, pozice, rozpis) for p in zadani.pravidla)

    volni.sort(key=poradi)
    for skupina in combinations(volni, misto.pocet):
        kvalifikace_ok = all(
            sum(nazev in zadani.lekari[lekar] for lekar in skupina) >= pocet
            for nazev, pocet in misto.kvalifikace.items())
        if kvalifikace_ok and all(p.skupina_smi(skupina, pozice) for p in zadani.pravidla):
            yield skupina


def pokracovani(zadani, rozpis):
    """Rozpisy delší o jedno místo, které mají šanci na dokončení."""
    for skupina in skupiny(zadani, rozpis):
        novy = rozpis + [skupina]
        if all(p.lze_dokoncit(novy) for p in zadani.pravidla):
            yield novy


def hledej(zadani, rozpis, kontrola):
    """Postupně vrací všechny úplné rozpisy, které začínají daným rozpisem."""
    kontrola()      # tady se výpočet umí pozastavit nebo ukončit
    if len(rozpis) == len(zadani.mista):
        yield rozpis
        return
    for novy in pokracovani(zadani, rozpis):
        yield from hledej(zadani, novy, kontrola)


def rozdel(zadani, nejmene):
    """Rozdělí hledání na části = různé začátky rozpisu.

    Každý úplný rozpis má právě jeden začátek, proto se žádná práce
    nedělá dvakrát a nic se nevynechá.
    """
    casti = [[]]
    for _ in zadani.mista:
        if not casti or len(casti) >= nejmene:
            break
        casti = [novy for cast in casti for novy in pokracovani(zadani, cast)]
    return casti


def _den_jde_obsadit(zadani, rozpis, konec):
    if len(rozpis) == konec:
        return True
    return any(_den_jde_obsadit(zadani, rozpis + [skupina], konec)
               for skupina in skupiny(zadani, rozpis))


def prekazky(zadani):
    """Rychlé důvody, proč rozpis určitě neexistuje. Prázdný seznam nic nezaručuje."""
    duvody = []
    for den in sorted({m.den for m in zadani.mista}):
        mista = [i for i, m in enumerate(zadani.mista) if m.den == den]
        # předchozí dny necháme prázdné, zkoumáme jen tenhle den
        if not _den_jde_obsadit(zadani, [()] * mista[0], mista[-1] + 1):
            duvody.append(f"den {den + 1} ({zadani.den_v_tydnu(den)}) nejde obsadit "
                          "ani samostatně")
    potreba = sum(m.pocet for m in zadani.mista)
    kapacita = sum(min([len(volna)] + [p.strop(lekar, volna) for p in zadani.pravidla])
                   for lekar, volna in zadani.dostupnost.items())
    if kapacita < potreba:
        duvody.append(f"je potřeba {potreba} služeb, lékaři jich zvládnou nejvýš {kapacita}")
    for p in zadani.pravidla:
        if not p.lze_dokoncit([]):
            duvody.append(f"nesplnitelné pravidlo {p.popis}")
    return duvody
