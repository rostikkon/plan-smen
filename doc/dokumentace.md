# Plánování směn v malé nemocnici – dokumentace

| | |
|---|---|
| Projekt | Plánování směn v malé nemocnici |
| Autor | Rostyslav Kononenko |
| Kontakt | rostyslav.kononenko7@gmail.com |
| Škola | SPŠE Ječná, Praha, předmět PV, třída C4, 2026/2027 |
| Datum vypracování | 31. 12. 2026 |
| Repozitář | https://github.com/rostikkon/plan-smen |

Jedná se o školní projekt.

## Obsah

1. [Požadavky](#1-požadavky)
2. [Architektura](#2-architektura)
3. [Běh aplikace](#3-běh-aplikace)
4. [Paralelní zpracování a synchronizace](#4-paralelní-zpracování-a-synchronizace)
5. [Instalace, spuštění a ovládání](#5-instalace-spuštění-a-ovládání)
6. [Konfigurace a formáty dat](#6-konfigurace-a-formáty-dat)
7. [Chybové stavy](#7-chybové-stavy)
8. [Testování](#8-testování)
9. [Rozhraní, závislosti a licence](#9-rozhraní-závislosti-a-licence)
10. [Autorství](#10-autorství)
11. [Verze a známé problémy](#11-verze-a-známé-problémy)

## 1. Požadavky

Program hledá přípustné rozpisy denních a nočních dvanáctihodinových služeb lékařů.
Přípustný je rozpis, který obsadí všechny služby a neporuší žádné závazné pravidlo.

| Č. | Funkční požadavek | Kde je splněn |
|---|---|---|
| F1 | Popsat libovolnou nemocnici bez zásahu do kódu | soubory v `konfigurace/` |
| F2 | Najít všechny rozpisy, zadaný počet, nebo hledat omezený čas | režimy `BEZ OMEZENI`, `LIMIT`, `TIMEOUT` |
| F3 | Nepočítat bez pokynu uživatele | příkaz `start` |
| F4 | Ovládat program i během výpočtu | `stav`, `pauza`, `pokracovat`, `restart`, `konec` |
| F5 | Změnit zadání během práce | upravit JSON a zadat `restart` |
| F6 | Zaznamenávat činnost procesů i pro případ havárie | složka `vystup`, příkaz `historie` |
| F7 | Srozumitelný výstup pro lékaře | `export` do HTML tabulky |
| F8 | Vysvětlit, proč rozpis neexistuje | `diagnoza` |

Nefunkční požadavky: skutečně paralelní výpočet ve více procesech, spuštění na školním PC
bez vývojového prostředí, žádné knihovny třetích stran.

```mermaid
flowchart LR
    U((Plánovač služeb))
    U --> A[Zadat lékaře a pravidla]
    U --> B[Spustit a restartovat výpočet]
    U --> C[Sledovat stav]
    U --> D[Pozastavit a obnovit]
    U --> E[Exportovat rozpisy]
    U --> F[Zjistit, co brání řešení]
    U --> G[Prohlédnout historii]
```

## 2. Architektura

| Soubor | Úloha |
|---|---|
| `src/hlavni.py` | vstupní bod, ochrana proti druhému spuštění |
| `src/menu.py` | příkazy uživatele |
| `src/nacteni.py` | čtení JSON a hlášení chyb |
| `src/export.py` | HTML tabulky |
| `src/ai_jadro/zadani.py` | převod a kontrola konfigurace |
| `src/ai_jadro/pravidla.py` | jednotlivá pravidla |
| `src/ai_jadro/hledani.py` | hledání rozpisů a dělení práce |
| `src/ai_jadro/pracovnik.py` | kód výpočetního procesu |
| `src/ai_jadro/rizeni.py` | spouštění procesů a sběr výsledků |
| `src/ai_jadro/diagnoza.py` | hledání překážejícího pravidla, varování |
| `src/ai_jadro/zaznam.py` | záznam činnosti |

```mermaid
classDiagram
    class Rizeni {
        +stav
        +rozpisy
        +spust(zadani, rezim, hodnota, procesu)
        +pauza()
        +pokracuj()
        +zastav()
        +prehled()
    }
    class Spojeni {
        +ukoly
        +vysledky
        +bezi
        +stop
        +nalezeno
    }
    class Zadani {
        +lekari
        +mista
        +pravidla
        +dostupnost
        +rozbal_dny(vyber)
    }
    class Pravidlo {
        +lekar_smi(lekar, pozice, rozpis)
        +skupina_smi(skupina, pozice)
        +lze_dokoncit(rozpis)
        +prednost(lekar, pozice, rozpis)
        +strop(lekar, volna)
    }
    class Zaznam {
        +zapis(text)
        +zavri()
    }
    Rizeni --> Zadani
    Rizeni --> Spojeni
    Rizeni --> Zaznam
    Zadani o-- Pravidlo
    Pravidlo <|-- Nemuze
    Pravidlo <|-- Pocitane
    Pocitane <|-- MaxSluzeb
    Pocitane <|-- MinSluzeb
    Pravidlo <|-- MaxZaSebou
    Pravidlo <|-- PoNociVolno
    Pravidlo <|-- NesmiSpolu
    Pravidlo <|-- JenS
    Pravidlo <|-- Preferuje
```

Použité návrhové vzory:

- **Strategy** – každé pravidlo je třída se stejným rozhraním. Hledání nezná konkrétní typy,
  jen se všech pravidel ptá, jestli je krok povolený.
- **Factory** – funkce `vytvor` vybere třídu pravidla podle klíče `typ` ve slovníku `TYPY`.
- **Producent – konzument** – řízení plní frontu částí práce, procesy z ní odebírají.

Nové pravidlo znamená novou třídu a jeden řádek v `TYPY`. Zbytek programu se nemění.

## 3. Běh aplikace

### Stavy výpočtu

```mermaid
stateDiagram-v2
    [*] --> PRIPRAVENO
    PRIPRAVENO --> POCITA: start
    PRIPRAVENO --> NEMA_RESENI: start, nalezena překážka
    POCITA --> PAUZA: pauza
    PAUZA --> POCITA: pokracovat
    POCITA --> HOTOVO: prohledáno vše
    POCITA --> NEMA_RESENI: prohledáno vše, nic nenalezeno
    POCITA --> LIMIT: nalezen zadaný počet
    POCITA --> TIMEOUT: vypršel čas
    POCITA --> ZASTAVENO: restart nebo konec
    PAUZA --> ZASTAVENO: restart nebo konec
    POCITA --> CHYBA: proces skončil chybou
```

Z každého koncového stavu lze zadat nový `start`. Jen `HOTOVO` a `NEMA RESENI` znamenají,
že je výsledek úplný.

### Průběh výpočtu

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant M as Menu
    participant R as Řízení
    participant P as Pracovník 1..n
    U->>M: start
    M->>R: spust(zadani)
    R->>R: hledá překážky, dělí práci na části
    R->>P: vytvoří procesy
    loop dokud jsou části ve frontě
        P->>R: odebere část z fronty úkolů
        P->>R: nalezené rozpisy do fronty výsledků
    end
    U->>M: pauza
    M->>R: shodí událost bezi
    P->>P: čeká
    U->>M: pokracovat
    M->>R: nastaví událost bezi
    P->>R: konec
    R->>R: zapíše KONEC a výsledný stav
```

### Hledání rozpisu

```mermaid
flowchart TD
    A[Další neobsazené místo] --> B[Vybrat lékaře, kteří smí nastoupit]
    B --> C[Zkusit další skupinu]
    C --> D{Vyhovuje kvalifikace a pravidla?}
    D -- ne --> C
    D -- ano --> E{Lze ještě splnit minima?}
    E -- ne --> C
    E -- ano --> F{Je rozpis úplný?}
    F -- ne --> A
    F -- ano --> G[Uložit rozpis a zkusit další skupinu]
    G --> C
    C -- skupiny došly --> H[Vrátit se o místo zpět]
```

Jde o prohledávání s návratem (backtracking). Zakázaná větev se opustí hned, takže se
nezkouší všechny kombinace. Lékaři s menším počtem služeb jdou na řadu dřív, proto jsou
rozpisy vyrovnanější. Preference (`preferuje`) mění jen toto pořadí a nic nezakazují.

## 4. Paralelní zpracování a synchronizace

Vlákna v běžném Pythonu výpočet nezrychlí, protože kvůli GIL běží Python kód vždy jen
v jednom z nich. Program proto používá samostatné **procesy** (`multiprocessing`).

**Rozdělení práce.** Řízení vytvoří různé začátky rozpisu, přibližně 50 nebo více na proces.
Každý úplný rozpis má právě jeden začátek, proto se nic nepočítá dvakrát a nic nechybí.
Rychlejší proces si z fronty prostě vezme další část.

| Prostředek | K čemu slouží | Proč právě tento |
|---|---|---|
| `Queue` úkolů | rozdává části práce | každou část dostane právě jeden proces |
| `Queue` výsledků, nejvýš 1000 zpráv | předává rozpisy řízení | plná fronta procesy přibrzdí a nedojde paměť |
| `Event` `bezi` | pauza a pokračování | čekající proces nezatěžuje procesor |
| `Event` `stop` | společné ukončení | jeden pokyn platí pro všechny |
| `Value` `nalezeno` se zámkem | společný počet rozpisů | bez zámku by dva procesy mohly přepsat stejné číslo a `LIMIT` by nevyšel |
| `Array` bez zámku | statistiky procesů | do každé buňky zapisuje jediný proces |
| `Thread` v řízení | sbírá výsledky | menu může stále reagovat |

**Proti zaseknutí:**

- Při ukončení se nastaví i `bezi`, aby se pozastavené procesy probudily a skončily.
- Každý proces je na konci fronty zastaven vlastní značkou `None`.
- Řízení čte počítadlo bez zámku. Kdyby zámek držel proces, který zemřel, čekalo by navždy.
- Když proces zemře, ostatní se ukončí a stav je `CHYBA`, protože výsledek by nebyl úplný.
- Když zmizí hlavní program, pracovníci to poznají a skončí sami.

**Dva programy najednou** spustit nelze. Program drží zamčený soubor `beh.lock`. Zámek
při pádu uvolní systém Windows.

## 5. Instalace, spuštění a ovládání

Program potřebuje Windows a Python 3.8 nebo novější. Nic dalšího se neinstaluje.

1. Stáhnout repozitář.
2. Spustit dvojklikem `bin\spustit.bat`, nebo ve složce projektu příkazem `py src\hlavni.py`.
3. Zadat `start`.

| Příkaz | Význam |
|---|---|
| `start` | načte nastavení a zahájí hledání |
| `stav` | ukáže čas, počet rozpisů a činnost každého procesu |
| `pauza` | pozastaví výpočet |
| `pokracovat`, `resume` | obnoví výpočet |
| `restart` | načte nastavení znovu a začne od začátku |
| `export` | uloží rozpisy do `rozpis.html` |
| `diagnoza` | vynechává pravidla po jednom a ukáže, které překáží |
| `historie` | vypíše předchozí běhy a označí přerušené |
| `konec` | ukončí procesy i program |

**Varianta bez Pythonu.** Spustitelnou verzi vytvoří PyInstaller:

    pyinstaller --onedir --console --name PlanSmen --paths src src\hlavni.py

Vedle `PlanSmen.exe` musí ležet `nastaveni.json` a složka `konfigurace`.

## 6. Konfigurace a formáty dat

Všechny vstupy jsou JSON v kódování UTF-8. Neznámý klíč je chyba, aby se překlep neztratil.

### `nastaveni.json`

Všechny položky jsou povinné.

| Klíč | Hodnoty | Význam |
|---|---|---|
| `zadani` | cesta | soubor s popisem nemocnice |
| `rezim` | `BEZ OMEZENI`, `LIMIT`, `TIMEOUT` | kdy výpočet skončí |
| `hodnota` | číslo | počet rozpisů pro `LIMIT`, sekundy pro `TIMEOUT`, jinak 0 |
| `procesu` | celé číslo od 1, nebo 0 | počet procesů, 0 = podle počtu procesorů |

### Soubor se zadáním

| Klíč | Povinný | Význam |
|---|---|---|
| `nazev` | ne | název zadání |
| `dny` | ano | délka období ve dnech |
| `prvni_den` | ne | `po` až `ne`, výchozí `po` |
| `lekari` | ano | jméno a seznam kvalifikací |
| `obsazeni` | ano | kolik lékařů je potřeba na které službě |
| `pravidla` | ne | seznam pravidel |

Položka v `obsazeni` má povinné `sluzba` (`den` nebo `noc`) a `pocet`, nepovinné `dny`
a `kvalifikace`, například `{"chirurgie": 1}`. Pozdější řádek přepíše dřívější, takže lze
napsat obecný počet a pod něj výjimku pro víkend.

Klíč `dny` je seznam. Může obsahovat `"po"` až `"ne"`, `"vsedni"`, `"vikend"`, číslo dne
od 1 a rozsah `"8-14"`. Bez něj platí položka pro celé období.

| Typ pravidla | Povinné klíče | Nepovinné klíče | Význam |
|---|---|---|---|
| `nemuze` | `lekari` | `dny`, `sluzba` | lékař v tuto dobu neslouží |
| `max_sluzeb` | `pocet` | `lekari`, `dny`, `sluzba`, `za` | nejvyšší počet služeb |
| `min_sluzeb` | `pocet` | `lekari`, `dny`, `sluzba`, `za` | nejnižší počet služeb |
| `max_za_sebou` | `pocet` | `lekari`, `sluzba` | nejvýš tolik dnů po sobě |
| `po_noci_volno` | | `lekari` | po noční nesmí být další den denní |
| `nesmi_spolu` | `lekari` | `dny`, `sluzba` | nejvýš jeden z uvedených na službě |
| `jen_s` | `lekari`, `s` | `dny`, `sluzba` | slouží jen s někým ze seznamu `s` |
| `preferuje` | `lekari` | `dny`, `sluzba` | nezávazné přání |

Klíč `za` určuje, za jakou dobu se počítá: `den`, `tyden`, nebo `obdobi` (výchozí). Bez klíče
`lekari` platí pravidlo pro všechny lékaře. Omezení na jednu službu denně není samozřejmé,
musí se zapsat: `{"typ": "max_sluzeb", "pocet": 1, "za": "den"}`.

Příklad:

```json
{
  "nazev": "Interna",
  "dny": 7,
  "lekari": {"Adam": ["chirurgie"], "Barbora": [], "Cyril": []},
  "obsazeni": [
    {"sluzba": "den", "pocet": 1},
    {"sluzba": "noc", "pocet": 1}
  ],
  "pravidla": [
    {"typ": "max_sluzeb", "pocet": 1, "za": "den"},
    {"typ": "nemuze", "lekari": ["Adam"], "dny": ["po"]}
  ]
}
```

### Výstupy

Každý běh má vlastní složku `vystup/<datum_čas_název>`:

| Soubor | Obsah |
|---|---|
| `zadani.json` | kopie zadání, se kterým se počítalo |
| `rizeni.log` | start, pauzy a konec výpočtu |
| `pracovnik_N.log` | činnost jednoho procesu |
| `rozpisy.jsonl` | jeden rozpis na řádek, seznam skupin v pořadí den 1 denní, den 1 noční, den 2 denní… |

`rozpis.html` obsahuje pro každý rozpis tabulku s dnem, službou a jmény. V režimu `LIMIT`
se ukládají všechny nalezené rozpisy, v ostatních prvních 1000, další se jen počítají.

Záznam se po každém řádku zapisuje rovnou na disk. Běh, kterému chybí řádek `KONEC`,
označí příkaz `historie` jako přerušený.

## 7. Chybové stavy

| Hlášení nebo stav | Příčina | Řešení |
|---|---|---|
| `Soubor ... neexistuje.` | špatná cesta nebo spuštění z jiné složky | opravit cestu, použít `spustit.bat` |
| `Soubor ... ma chybu na radku N.` | neplatný JSON, často čárka | opravit uvedený nebo předchozí řádek |
| `V nastaveni chybi: ...` | chybí položka v `nastaveni.json` | doplnit ji |
| `neznámý lékař`, `neznámý klíč`, `neznámý den` | překlep v zadání | opravit podle textu chyby |
| `výpočet už běží` | druhý `start` během výpočtu | použít `restart` |
| `Program uz bezi.` | jiné okno s programem | zavřít první program |
| `NEMA RESENI` | pravidla si odporují nebo chybí lidé | zadat `diagnoza` |
| `CHYBA` | proces skončil chybou | podívat se do `pracovnik_N.log`, zadat `start` |

Program také varuje, když zadání dovolí 24 hodin v kuse nebo denní službu hned po noční.
Výpočet tím nezakáže, rozhodnutí je na uživateli.

## 8. Testování

Automatické testy (15) se spouští příkazem `py -m unittest discover -s test -v`.
Dne 31. 12. 2026 prošly všechny, na Windows 10, Python 3.12.

| Oblast | Jak se ověřuje |
|---|---|
| Správnost | VO1 má přesně 4 rozpisy; zkrácené VU3 se shoduje s vyzkoušením všech kombinací |
| Úplnost | počet rozpisů VT2 se shoduje s nezávislým výpočtem po dnech |
| Dělení práce | části se nepřekrývají a dohromady dají všechny rozpisy |
| Pravidla | nalezený rozpis O4V se kontroluje samostatným kódem |
| Ovládání | limit, timeout, pauza, pokračování, zastavení z pauzy |
| Odolnost | zabitý proces, proces mrtvý se zámkem, chybná zadání |

Výsledky ukázkových zadání (6 procesů):

| Zadání | Režim | Výsledek | Čas výpočtu |
|---|---|---|---|
| VO1 | bez omezení | 4 rozpisy | do 1 s |
| VT2 | bez omezení | 4 066 278 rozpisů | 28,7 s |
| VU3 | limit 10 | 10 různých rozpisů | 0,1 s |
| O4V | limit 1 | rozpis na 4 týdny | 0,1 s |
| R5X | bez omezení | neexistuje, v pátek jsou 2 lékaři na 4 místa | ihned |

Zrychlení na zadání VT2 zkráceném na 6 dní: 1 proces 21,2 s, 6 procesů 5,5 s, tedy 3,9×.
Méně než 6× je to kvůli spouštění procesů, společnému počítadlu a nestejně velkým částem.

**Splnění požadavků:** F1 až F8 jsou splněny. Běh na školním PC je potřeba ověřit na místě.

## 9. Rozhraní, závislosti a licence

- **Knihovny třetích stran:** žádné, jen standardní knihovna Pythonu.
- **Nástroj pro sestavení EXE:** PyInstaller 6.22.3, k běhu z Pythonu není potřeba.
- **Rozhraní:** konzole a soubory. Program nepoužívá databázi, síť ani externí služby.
- **Licence:** projekt vznikl jako školní práce a nemá přiloženou open-source licenci.
  Python má licenci PSF. PyInstaller má licenci GPL s výjimkou, která dovoluje šířit
  sestavené programy pod libovolnou licencí.
- **Omezení použití:** pravidla jsou modelová. Program nenahrazuje kontrolu podle zákoníku
  práce a není určen pro skutečný provoz nemocnice. Ukázková jména jsou smyšlená.

## 10. Autorství

| Část | Autor |
|---|---|
| `src/hlavni.py`, `src/menu.py`, `src/nacteni.py`, `src/export.py`, `nastaveni.json`, dokumentace, README | Rostyslav Kononenko |
| `src/ai_jadro/`, `test/`, `konfigurace/`, `bin/`, dokumentace, README | AI (Claude) podle zadání autora projektu |

## 11. Verze a známé problémy

| Verze | Datum | Obsah |
|---|---|---|
| 0.1 | 30. 12. 2026 | výpočetní jádro, pravidla, testy |
| 0.2 | 31. 12. 2026 | menu, načítání, export; oprava zaseknutí po smrti procesu se zámkem |
| 1.0 | 31. 12. 2026 | dokumentace a spouštěcí soubor |

Známá omezení:

- Když řešení neexistuje ze složitějšího důvodu, důkaz může trvat velmi dlouho. Pomůže
  režim `TIMEOUT`; stav `TIMEOUT` bez rozpisu neznamená, že řešení neexistuje.
- `diagnoza` vynechává vždy jen jedno pravidlo. Když překáží dvě současně, nenajde je.
  Na každé pravidlo má 2 sekundy, pak odpoví `nevim`.
- `restart` s nulovou hodnotou u režimu `LIMIT` nebo `TIMEOUT` starý výpočet zastaví a nový
  nespustí. Stačí opravit hodnotu a zadat `restart` znovu.
- Po havárii se výpočet nedá dopočítat od místa přerušení, spouští se znovu.
- Preference ovlivňují pořadí hledání, nezaručují nejlepší možný rozpis.
- Program je kvůli zámku souboru určen jen pro Windows.
