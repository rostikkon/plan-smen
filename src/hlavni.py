"""hlavni.py - spuštění programu"""
import msvcrt
import multiprocessing

from ai_jadro.rizeni import Rizeni
from menu import menu

# bez toho by každý proces spustil program znovu
if __name__ == "__main__":
    multiprocessing.freeze_support()  # kvůli .exe

    try:
        # soubor zůstane otevřený až do konce
        zamek = open("beh.lock", "w")
        msvcrt.locking(zamek.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print("Program uz bezi.")
    else:
        menu(Rizeni(), "nastaveni.json")
