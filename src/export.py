"""export.py - uloží rozpisy do HTML tabulky"""
import html


def uloz_html(zadani, rozpisy, cesta):
    with open(cesta, "w", encoding="utf-8") as soubor:
        soubor.write("<meta charset='utf-8'><h1>Rozpis sluzeb</h1>")

        # každý rozpis má svou tabulku
        for rozpis in rozpisy:
            soubor.write("<table border='1'>")
            soubor.write("<tr><th>Den</th><th>Den v tydnu</th><th>Sluzba</th><th>Lekari</th></tr>")

            for misto, skupina in zip(zadani.mista, rozpis):
                den = misto.den + 1  # dny jsou od nuly
                den_v_tydnu = zadani.den_v_tydnu(misto.den)
                jmena = html.escape(", ".join(skupina))  # kvůli znaku <
                soubor.write(f"<tr><td>{den}</td><td>{den_v_tydnu}</td>")
                soubor.write(f"<td>{misto.sluzba}</td><td>{jmena}</td></tr>")

            soubor.write("</table><br>")
