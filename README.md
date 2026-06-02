# EasyBid – podpora rozhodovania v aukciách

Klasická webová aplikácia (**Flask + HTML/CSS/JS**) nad históriou reverzných (znižných)
aukcií. Žiadna externá platforma, žiadna platená služba – celý kód je váš a nasaditeľný
na vlastný server alebo akýkoľvek free tier. Grafy sú vlastné (HTML/CSS/SVG), bez externých
JS knižníc.

Dve sekcie:

- **🏛️ Vyhlasovateľ / Obstarávateľ** – akú stratégiu a nastavenia zvoliť pre danú kategóriu, aby som dosiahol najlepšiu cenu *(hotové)*
- **🏷️ Dodávateľ / Uchádzač** – ako ďaleko zájsť v aukcii (očakávaný pokles ceny, víťazná úroveň) *(hotové)*

Všetky čísla sa porovnávajú len v rámci **porovnateľných skupín produktov**
(kategória × podkategória), nie naprieč nimi.

## Štruktúra priečinka

```
EasyBid/
├── server/
│   └── app.py               # Flask backend: HTML stránky + JSON API
├── core/                    # framework-agnostická logika (žiadny web framework)
│   ├── config.py            # metadáta stratégií, labely
│   ├── dataio.py            # načítanie precomputed tabuliek (pandas + lru_cache)
│   ├── recommend.py         # ranking stratégií (shrinkage, verdikt)
│   ├── text.py              # vety v ľudskej reči
│   └── quality.py           # confidence úrovne
├── templates/               # Jinja2 HTML (base, home, vyhlasovatel)
├── static/
│   ├── css/style.css        # štýly
│   └── js/vyhlasovatel.js   # fetch API + vlastné grafy (bary, meter, histogram)
├── pipeline/                # predspracovanie dát (spúšťa sa len pri zmene dát)
│   ├── step3_dataquality.py     # → precomputed/master_flagged.csv
│   ├── step4_peer_tables.py     # → peer_index.csv, peer_strategy_stats.csv (vyhlasovateľ)
│   └── step5_bid_trajectories.py # → supplier_trajectory_stats.csv, supplier_curve.csv (dodávateľ)
├── precomputed/             # predpočítané tabuľky, ktoré appka číta za behu
├── requirements.txt
└── README.md
```

> Surové dáta (`master.csv`, `T1–T4`) zostávajú v nadradenom priečinku `EO/`.
> Aplikácia ich **za behu nepotrebuje** – číta len `precomputed/*.csv`.

## Rýchly štart (kopíruj-vlož)

Potrebuješ **Python 3.10+**. Všetky príkazy spúšťaj z priečinka `EasyBid`.

### Windows (PowerShell)

```powershell
cd D:\Dominik\TUKE\2025-2026\EO\EasyBid

# 1) (odporúčané) virtuálne prostredie
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2) stiahnutie závislostí
pip install -r requirements.txt

# 3) spustenie backendu + frontendu (Flask servíruje oboje)
python server\app.py
```

### macOS / Linux (bash)

```bash
cd EasyBid

# 1) (odporúčané) virtuálne prostredie
python3 -m venv .venv
source .venv/bin/activate

# 2) stiahnutie závislostí
pip install -r requirements.txt

# 3) spustenie backendu + frontendu
python server/app.py
```

Potom otvor v prehliadači:

**→ http://localhost:8000**

Frontend (HTML/CSS/JS) servíruje priamo Flask – netreba nič osobitné spúšťať.
Zastavíš ho cez `Ctrl+C`.

### Alternatívne cez Flask CLI

```bash
flask --app server.app run --port 8000
```

Port sa dá zmeniť premennou `PORT` (napr. `PORT=5000 python server/app.py`).

> **Tip (Windows):** ak `python` nie je v PATH, skús `py -3 server\app.py`.
> Ak port 8000 obsadí starý proces, zmeň port cez `PORT` alebo ho ukonči.

## API (JSON)

| Endpoint | Popis |
|----------|-------|
| `GET /api/tree` | kategórie → podkategórie (pre selektory) |
| `GET /api/quality` | súhrn kvality dát (banner) |
| `GET /api/recommend?kateg=&subkateg=&vol=` | odporúčanie pre vyhlasovateľa + dáta pre grafy |
| `GET /api/supplier_types` | typy aukcií + úroveň dostupnosti bid dát |
| `GET /api/supplier?strategy=&kateg=&subkateg=` | guidance pre dodávateľa (pokles, víťazná úroveň, krivka) |

`vol` je `ALL` / `small` / `med` / `large`. Pre dodávateľa majú bid dáta len
ERMMA (plne) a poptavka (jednorazová); ostatné typy bidy nemajú.

## Regenerovanie predpočítaných dát (nepovinné)

Ak sa zmenia zdrojové dáta (`../master.csv`):

```bash
cd EasyBid
python pipeline/step3_dataquality.py      # data-quality flagy
python pipeline/step4_peer_tables.py      # peer-group benchmarky (vyhlasovateľ)
python pipeline/step5_bid_trajectories.py # bid trajektórie (dodávateľ) – číta ../T4
```

## Nasadenie (deploy)

Je to bežná Flask aplikácia, takže ju nasadíš kdekoľvek:

- **Vlastný server / VPS:** `pip install gunicorn` a `gunicorn -w 2 -b 0.0.0.0:8000 server.app:app` (z priečinka EasyBid).
- **Free tier (Render/Railway a pod.):** build `pip install -r requirements.txt`, start `gunicorn server.app:app`.
- **Lokálne:** stačí `python server/app.py`.

Stačí, aby priečinok `precomputed/` bol nasadený spolu s appkou.

## Poznámky

- Dáta sú simulované (TenderBee). Z 12 970 tendrov má spoľahlivú úsporu len ~4 381
  (referenčná cena chýba v 65 % a 173 záznamov je vylúčených ako zjavne chybných –
  napr. víťazná cena 0 € → „100 % úspora"). Appka to transparentne uvádza.
- Grafy sú zámerne **manažérske** (ranked bary, meter, histogram) – žiadne boxploty.
- Poradie stratégií zohľadňuje veľkosť vzorky (shrinkage), ale zobrazené čísla sú
  skutočné mediány; úpravu vidíš v stĺpci „Úprava" v tabuľke.
- Panel **Nastavenia živej aukcie (ERMMA)** ukazuje, ktoré nastavenia používali
  najúspešnejšie aukcie (top tretina podľa úspory) oproti zvyšku. Platí len pre
  živé (ERMMA) aukcie – pri obálkovej/zapečatenej je živé kolo passé.
- **Filter krajiny** je nepovinný; po jeho zapnutí sa štatistiky prepočítajú len
  z danej krajiny (objem sa ignoruje, vzorka je menšia – appka na to upozorní).

## Dizajn

Editoriálno-analytický štýl „Procurement Intelligence": teplý papierový podklad,
display serif **Fraunces** (nadpisy), **Hanken Grotesk** (text) a **IBM Plex Mono**
(čísla, tabular figures). Fonty sú **self-hostované** v `static/fonts/` (16 woff2,
latin + latin-ext pre slovenskú/českú diakritiku) – appka nepotrebuje internet ani
Google Fonts. Grafy sú vlastné (HTML/CSS/SVG), žiadna externá JS knižnica.

Projekt: Elektronické obstarávanie, TUKE 2025/2026.
