"""menu.py - příkazy pro ovládání programu"""
from ai_jadro.diagnoza import varovani, zkus_bez_pravidel
from ai_jadro.rizeni import REZIMY
from ai_jadro.zaznam import prehled_behu
from export import uloz_html
from nacteni import nacti_json, nacti_zadani


# používá start i restart
def spust_vypocet(rizeni, cesta_nastaveni, restart=False):
    nastaveni = nacti_json(cesta_nastaveni)
    zadani = nacti_zadani(nastaveni["zadani"])
    rezim = nastaveni["rezim"]
    hodnota = nastaveni["hodnota"]
    procesu = nastaveni["procesu"]
    if rezim not in REZIMY:
        raise ValueError(f"neznamy rezim {rezim}")

    for text in varovani(zadani):
        print("Pozor:", text)

    # starý výpočet zastaví, až když je nastavení načtené
    if restart:
        rizeni.zastav()
    rizeni.spust(zadani, rezim, hodnota, procesu)
    print("Stav:", rizeni.stav)

    # když rozpis nejde udělat, vypíše proč
    for duvod in rizeni.duvody:
        print("Duvod:", duvod)


def vypis_stav(rizeni):
    prehled = rizeni.prehled()
    pracovnici = prehled.pop("pracovnici")
    for nazev, hodnota in prehled.items():
        print(nazev, "=", hodnota)
    for p in pracovnici:
        print(f"proces {p['cislo']}: cast {p['cast']}, kroky {p['kroky']}, rozpisy {p['rozpisy']}")


def menu(rizeni, cesta_nastaveni):
    print("Prikazy: start, stav, pauza, pokracovat, restart, export, diagnoza, historie, konec")

    while True:
        prikaz = input("> ").strip().lower()
        try:
            # bez startu ještě není co ukázat
            if prikaz in ("export", "diagnoza") and rizeni.beh is None:
                print("Nejdriv zadej start.")
            elif prikaz == "start":
                spust_vypocet(rizeni, cesta_nastaveni)
            elif prikaz == "stav":
                vypis_stav(rizeni)
            elif prikaz == "pauza":
                rizeni.pauza()
            elif prikaz in ("pokracovat", "resume"):
                rizeni.pokracuj()
            elif prikaz == "restart":
                spust_vypocet(rizeni, cesta_nastaveni, restart=True)
            elif prikaz == "export":
                uloz_html(rizeni.zadani, rizeni.rozpisy, "rozpis.html")
                print("Ulozeno do rozpis.html, rozpisu:", len(rizeni.rozpisy))
            elif prikaz == "diagnoza":
                for popis, vysledek in zkus_bez_pravidel(rizeni.zadani):
                    print(popis, "-", vysledek)
            elif prikaz == "historie":
                for nazev, posledni in prehled_behu(rizeni.slozka):
                    print(nazev, "-", posledni)
            elif prikaz == "konec":
                rizeni.zastav()
                return
            else:
                print("Neznamy prikaz.")
        except KeyError as chyba:
            print("V nastaveni chybi:", chyba)
        except (ValueError, RuntimeError) as chyba:
            print("Chyba:", chyba)
