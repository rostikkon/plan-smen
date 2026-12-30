"""Záznam činnosti. Každý proces píše do svého souboru, takže se nemusí zamykat."""
import os
from datetime import datetime


class Zaznam:
    def __init__(self, cesta):
        self.soubor = open(cesta, "a", encoding="utf-8")

    def zapis(self, text):
        cas = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.soubor.write(f"{cas} PID {os.getpid()} {text}\n")
        self.soubor.flush()
        os.fsync(self.soubor.fileno())  # na disk hned, přežije i restart počítače

    def zavri(self):
        self.soubor.close()


def prehled_behu(slozka):
    """Seznam (název běhu, poslední řádek). Běh bez řádku KONEC byl přerušen."""
    behy = []
    if not os.path.isdir(slozka):
        return behy
    for nazev in sorted(os.listdir(slozka)):
        cesta = os.path.join(slozka, nazev, "rizeni.log")
        if os.path.isfile(cesta):
            with open(cesta, encoding="utf-8", errors="replace") as soubor:
                radky = soubor.read().splitlines()
            posledni = radky[-1] if radky else ""
            behy.append((nazev, posledni if "KONEC" in posledni else "PŘERUŠENO: " + posledni))
    return behy
