---
name: zangboekje-lokaal
description: Maak een Zie Ze Zingen-zangboekje (.docx) rechtstreeks in Claude, zonder naar app.thibaultsmet.be te moeten gaan. Gebruik deze skill wanneer de gebruiker vraagt om een zangboekje te maken, liedjes te bundelen, of een boekje te genereren voor een locatie/datum. Werkt met dezelfde huisstijl (Anton-titel, QR's, logo) als de webapp.
---

# Zangboekje maken (lokaal, zonder de webapp)

Deze skill genereert exact hetzelfde `.docx`-zangboekje als app.thibaultsmet.be
(zelfde titelblok, voetteksten, refrein-opmaak), maar volledig lokaal: jij haalt
de liedteksten op via je eigen Google Drive-connector, en een bijgeleverd
Node-scriptje (`generate.js`) bouwt er het Word-document van.

**Vereisten bij de gebruiker:**
- Een Google Drive-MCP-connector die verbonden is met een account dat toegang
  heeft tot de Zie Ze Zingen-liedjesmappen (zelfde Drive als de webapp gebruikt).
- Node.js, en éénmalig `npm install` uitgevoerd in deze skill-map.

Als er geen Drive-connector beschikbaar is in de huidige sessie, zeg dat
expliciet en vraag de gebruiker die eerst te verbinden (of geef aan dat je de
liedjesteksten ook rechtstreeks geplakt kan krijgen als alternatief).

## Vaste configuratie

- **Liedjesmappen** (doorzoek beide; de tweede is een aparte map met losse/
  nieuwere liedjesteksten die niet in de hoofdmap staan):
  - Hoofdmap: `1GbeENs6xVQSepbiw20Hj59voZi6POvXL`
  - Extra map ("APARTE LIEDJESTEKSTEN"): `1f6igPqbcTX_SAMsBfGsrWLOuC1DQhOTp`
- **Bestandsnaam van het resultaat**: `JJJJ-MM-DD Locatie.docx`

## Workflow

### Stap 0 — Skill bijwerken (stil, elke keer)

Deze map is een git-clone van Geertruis eigen fork
https://github.com/media-ziezezingen/zangboekje-skill (remote `origin`, branch
`main`). Die fork is de bron van waarheid; de originele repo van Thibault
(https://github.com/smetthibault-oss/zangboekje-skill, remote `thibault`) is
verouderd en haal je **niet** binnen (Geertrui, 26/11/2026).

Haal vóór je begint de laatste versie van de fork op:

```bash
git fetch origin && git rebase origin/main
```

**Niet** `git reset --hard`: er kunnen lokale commits op de branch
`nummering-en-oud-regel` staan die nog niet naar de fork gepusht zijn. Lukt de
rebase niet (conflict), doe dan `git rebase --abort` en werk verder met de lokale
versie. Na een aanpassing aan de skill: commit lokaal en push naar de fork
(`git push origin HEAD:main`) zodat ze daar ook staat.

(Working directory = deze skill-map.) Als er iets nieuws binnenkwam in
`package.json`, draai dan ook `npm install`. Als dit faalt (geen internet, of de
map is geen git-clone), ga dan gewoon verder met de lokale versie en zeg er kort
bij dat de skill mogelijk niet up-to-date is — blokkeer de rest van de workflow
er niet op.

### Stap 1 — Info verzamelen

Vraag (in één bericht als het nog ontbreekt): **locatie** + **datum** + de
**lijst liedjes** (titel + artiest, of een genummerde lijst zoals gebruikers
die ook op de webapp plakken, bv. "1. Titel - ARTIEST").

### Stap 2 — Liedjes opzoeken in Drive

Gebruik de Google Drive-connector die in deze sessie beschikbaar is (het
zoek-tool, vaak `search_files` genoemd) om elke titel te vinden. Zoek in
**beide** mappen hierboven (`parentId` van elke map, met `or` ertussen als de
tool dat toelaat, anders twee losse zoekopdrachten). Voeg geen exacte
schrijfwijze-eisen toe — zoek los op een paar kernwoorden uit de titel, want
brongebruikers spellen titels niet altijd identiek (streepjes, hoofdletters,
"Sera" vs "Sera Sera", ...).

Kies bij twijfel tussen meerdere treffers de meest recent aangepaste versie,
en negeer bestanden die beginnen met `0_` of met `Kopie van ` (werkkopieën),
en bestanden waarvan de naam eindigt op `_oud` (vervangen oude versies; lees die
nooit, ook niet als er geen andere treffer is).

Meld liedjes die je nergens vindt expliciet aan de gebruiker in plaats van ze
zomaar over te slaan.

### Stap 3 — Tekst ophalen (parallel, één beurt)

**Liedjes als .docx** (de standaard sinds 26/11/2026): lees ze lokaal uit de
door Drive voor desktop gesynchroniseerde map `APARTE LIEDJESTEKSTEN` op de Mac
en bouw de payload met het script, zodat de liedtekst nooit door Claude
overgetypt wordt:

```bash
python3 scripts/docx-naar-payload.py tmp/payload.json "<subtitel>" JJJJ-MM-DD \
  "Titel - ARTIEST=<pad>/Titel - ARTIEST.docx" ...
```

Het script neemt de opmaak per stukje over: **vet**, *cursief* (ook als maar
een deel van de regel vet of cursief is, bv. losse vette woorden of
"... nobody! - **Making all ...**") en tabs. Een tab blijft een tab (geen
spaties), zodat een tweede kolom (backing vocals, echo's, bv. "Ahh, la, la, la"
naast het refrein) in het boekje recht onder elkaar staat. `generate.js` maakt
van elke reeks tabs één tab naar één gemeenschappelijke tabstop per liedje, ruim
rechts van het langste linkerdeel en ongeveer op de plaats waar de kolom in de
bron stond (Geertrui, 02/12/2026). Lijn kolommen dus nooit uit met spaties.

Een bestand dat "cloud-only" is, haal je eerst binnen (bv. device_stage_files).
Druk liedteksten nooit af in de uitvoer; controleer met tellingen.

**Liedjes die nog een Google Doc zijn**: Claude kan die tekst niet overnemen
in een boekje (auteursrecht: Claude schrijft geen volledige songteksten uit).
Vraag Geertrui die docs als zip te downloaden (Drive: selecteren → Downloaden);
zet de .docx'en uit de zip in `APARTE LIEDJESTEKSTEN` en verwijder daarna de oude
Google Docs (zie hieronder). Gebruik daarna het script hierboven.

### Stap 4 — Payload schrijven

Schrijf (Write-tool) een JSON-bestand, bv. naar
`<skill-map>/tmp/payload.json`:

```json
{
  "locatie": "WZC Ter Hovingen",
  "datum": "2026-10-22",
  "songs": [
    { "naam": "Titel - ARTIEST", "lyrics": "eerste regel\ntweede regel\n\n**Refrein-regel**\n..." }
  ]
}
```

- `naam`: titel + artiest, **exact zoals die in de Drive-bestandsnaam staat** (dat is
  ook wat in de liedjeslijst op de cover én als kop boven het liedje komt). Neem de
  schrijfwijze van de gebruiker niet over als die afwijkt van de bestandsnaam.
  Naamgeving (afspraak met Geertrui):
  - Gewoon liedje: `Titel - ARTIEST`, bv. `J’attendrai - RINA KETTY`. De artiest
    staat **altijd in drukletters** (dus `Rien de rien - EDITH PIAF`, niet
    `Edith Piaf`). Staat een bestand in Drive met de artiest niet in drukletters,
    hernoem het dan (nieuw document met juiste titel + kop, oude met `_oud`).
  - Mashup/medley: begint met `Mash-up: `, de liedjes gescheiden door ` / `, en
    eventueel de artiesten erachter na ` - `, ook gescheiden door ` / `. Bv.
    `Mash-up: Kleine Cafe / Twee ogen zo blauw / Champs-elysées`,
    `Mash-up: What a wonderful world / Thank you for the music - LOUIS ARMSTRONG / ABBA`,
    `Mash-up: Leef / De Meeste dromen zijn bedrog / Bella Ciao`.
  - **Bestandsnamen in Drive bevatten nooit "/"** (Geertrui, 26/11/2026): Drive op
    de Mac kan geen "/" in een bestandsnaam zetten. Gebruik in de bestandsnaam
    " + " als scheider, bv. `Mash-up: Kleine Cafe + Twee ogen zo blauw + Champs-elysées.docx`,
    `Whole Lotta Rosie Lyrics - AC-DC.docx`. In de payload (`naam`) en in het boekje
    zet je bij mash-ups " + " terug om naar " / " (`Mash-up: A / B`); in de Excel
    blijft de schrijfwijze met " / ".
  - **In het boekje (docx én pdf) staan bij mash-ups GEEN artiestnamen**, in de
    inhoudstafel én in de kop boven het liedje: enkel `Mashup: Titel A / Titel B`
    (Geertrui, 29/10/2026). `generate.js` knipt alles na ` - ` zelf weg als de naam
    begint met "Mashup"/"Mash-up"/"Mash up". De Drive-naam en `naam` in de payload
    blijven volledig (mét artiesten); pas daar niets aan.
  - Vind je in Drive een mashup die nog niet zo heet (bv. "Mash up A + B",
    "A, B, C MEDLEY"), stel dan voor om ze te hernoemen (nieuw document met de
    juiste titel + kop, oude met suffix `_oud`).
- `lyrics`: de opgehaalde tekst, **letterlijk en ongewijzigd** (de connector levert
  markdown: `**vet**`, `*cursief*`, `### kop`, lege alinea's als regel met spaties — het
  script begrijpt dat formaat zelf, ook de `****`-artefacten tussen vette regels).
  Het enige dat jij aanpast:
  - **Verwijder de titelregel(s) bovenaan** als die de titel van het liedje zijn
    (meestal `### **13. Titel - ARTIEST**` of een vetgedrukte eerste regel met
    nummer/artiest). Is de eerste regel gewoon liedtekst, laat ze dan staan —
    verwijder nooit echte tekst.
  - **Knip er andere liedjes uit** die per ongeluk achter dit liedje in hetzelfde
    document staan (bv. een volledig tweede lied met eigen kop na het laatste refrein).
- Een regel die uitsluitend "Refrein", "Chorus", "Ref" (met of zonder ":") is, wordt
  automatisch **vet** "REFREIN" — typ in dat geval de volledige refreintekst dus niet
  nog eens uit.
- **Bestaat een gevraagd liedje (of een deel van een mashup) niet in Drive**: verzin
  of "reconstrueer" nooit liedtekst. Laat het liedje weg en meld het expliciet aan het
  eind aan de gebruiker.

### Stap 4b — Hoofdlettercontrole (ALTIJD, vóór het genereren)

Geertrui (04/12/2026): elke regel begint met een hoofdletter, en een losse "i" in
een Engelse tekst is altijd "I" (ook I'm, I'll, I've, I'd). Controleer dat vóór
elk boekje:

```bash
python3 scripts/hoofdletter-check.py payload.json
```

Het script controleert ook het deel na een tab (2e kolom) en slaat de i-controle
over bij Nederlandstalige teksten. Het toont per liedje enkel aantallen en
regelnummers met de eerste twee woorden, geen volledige liedtekst.

- Zijn er afwijkingen: **toon Geertrui ELKE keer eerst een voorbeeld met de
  afwijkingen fluo (geel) gemarkeerd**, vóór je iets aanpast (Geertrui, 04/12/2026):
  ```bash
  python3 scripts/hoofdletter-check.py payload.json --preview tmp/voorbeeld.json
  node generate.js tmp/voorbeeld.json tmp/voorbeeld.docx   # dan soffice → PDF
  ```
  Stuur de voorbeeld-PDF (`VOORBEELD hoofdletters - Locatie.pdf`) plus een
  afbeelding van enkel de pagina's met fluo, meld kort per liedje het aantal en
  wat er mis is, en **stel voor ze aan te passen. Pas niets aan zonder haar "ja".**
  (`generate.js` toont tekst tussen ⟦ ⟧ fluo; in een echt boekje staat die nooit.)
  Het voorbeeld gaat niet naar Drive.
- Zegt ze ja: `python3 scripts/hoofdletter-check.py payload.json --fix`, en
  draai daarna de controle opnieuw (moet "OK" geven). Stel daarbij ook voor om
  dezelfde correcties in de aparte liedjesbestanden in `APARTE LIEDJESTEKSTEN`
  te maken, zodat het volgende boekje ze vanzelf heeft: per bestand
  `python3 scripts/hoofdletter-docx.py in.docx uit.docx` (opmaak blijft), de
  oude hernoemen met `_oud`, de nieuwe onder de gewone naam in de map zetten, en
  de payload opnieuw uit de bestanden opbouwen.
- Zegt ze nee: genereer met de tekst zoals hij is.

### Stap 5 — Genereren

**Gebruik `scripts/genereer-en-pdf.sh payload.json uit.docx`** (docx + PDF in één
keer). Het controleert met `pdffonts` dat Anton in de PDF zit en genereert anders
opnieuw: bij sommige (willekeurige) font-sleutels laat LibreOffice het ingesloten
Anton weg (gezien op 04/12/2026).

Voer uit (Bash-tool, working directory = deze skill-map):

```bash
node generate.js tmp/payload.json "tmp/2026-10-22 WZC Ter Hovingen.docx"
```

Bij de eerste keer op een machine: als dit faalt met `Cannot find module 'docx'`,
draai eerst `npm install` in deze map en probeer opnieuw.

### Stap 6 — Uploaden naar Drive (optioneel) en opleveren

`generate.js` kan het resultaat meteen in een door **Google Drive voor desktop**
gesynchroniseerde map zetten, zodat het vanzelf in Drive verschijnt (bv. de map
"zangboekjes"). Geef die map mee als 3e argument, of zet ze eenmalig in het
bestand `uploadmap.txt` in deze skill-map (één regel, het volledige pad; dat
bestand is per computer en wordt niet overschreven bij updates):

```bash
node generate.js tmp/payload.json "tmp/2026-10-22 WZC Ter Hovingen.docx" "G:/Mijn Drive/zangboekjes"
```

- Bestaat er al een `uploadmap.txt`, gebruik die dan gewoon (geen 3e argument nodig).
- Is er nog geen uploadmap ingesteld: vraag de gebruiker één keer of hij/zij Google
  Drive voor desktop gebruikt en in welke map de zangboekjes moeten komen, schrijf
  dat pad in `uploadmap.txt`, en genereer opnieuw. Heeft de gebruiker geen Drive
  voor desktop, sla het uploaden dan over.
- Upload de .docx **niet** via de Drive-connector (`create_file` met base64): het
  bestand is ~800 KB, veel te groot om betrouwbaar door te geven.

Bevestig het resultaat (output toont "GEKOPIEERD NAAR DRIVE-MAP" als het gelukt is)
en geef het `.docx`-bestand aan de gebruiker (SendUserFile of gelijkaardig).

### Waar de bestanden komen (afspraken met Geertrui)

- **Zangboekjes** gaan in de werkmap `zangboekjes`
  (Drive-map-id `1nyWhorPb3wIJAW06wZrEKjWAn8QfP3h1`; op de Mac:
  `~/Library/CloudStorage/GoogleDrive-geertruiziezedoen@gmail.com/Mijn Drive/0.ZZZ/REPERTOIRE ZZZ/zangboekjes`).
  Nooit los in de hoofdmap van Mijn Drive.
- **Uitzondering: Gruut-boekjes** gaan in `REPERTOIRE ZZZ/Gruut 26-27 zangboekjes`
  (Drive-map-id `1aKV3n6uwVPZSFzERM1Tfhj6FCgjP_aJ1`), naast de vorige Gruuts.
  Naam `JJJJ-MM-DD Gruut N.docx`, subtitel `Gruut N - DD.MM.JJ` (veld `locatie` =
  `Gruut N`). De data staan in de kop van "Alle liedjes van ZZZ.xlsx"
  (bv. "Gruut 3 Ma 09/11").
- Ontbreekt een liedtekst in de liedjesmappen, zoek ze dan in vorige zangboekjes
  (ook oude Gruut-boekjes en "2023_Gruut_geheel") en bewaar ze als apart document
  in `APARTE LIEDJESTEKSTEN`. Let op: Drive's zoekfunctie geeft valse treffers
  (bv. "Teardrop" in Country Roads) — controleer de titel van het liedje.
- De **finale versie** in `zangboekjes` heet gewoon `JJJJ-MM-DD Locatie.docx`,
  zonder suffix. Er staat per boekje maar één versie in `zangboekjes`.
- **Alle vorige versies** (eerdere gegenereerde .docx'en en de Google Docs waarin
  Geertrui met de hand aanpaste) gaan naar de submap `zangboekjes/_oud`
  (Drive-map-id `1nQonofZwCq4rHGCva2SIJE9DlP0DvAkA`), nooit naar de prullenbak: ze
  wil haar handmatige aanpassingen kunnen terugzien. Hernoem ze daar naar
  `JJJJ-MM-DD Locatie_temp_v1`, `_temp_v2`, ... (genummerd op aanmaakdatum, oudste
  = v1; een .docx houdt zijn extensie, bv. `_temp_v3.docx`). Staan er al
  `_temp_vN`-versies, nummer dan verder.
- Komt er een nieuwe finale versie: verplaats de vorige finale naar `_oud` met het
  volgende `_temp_vN`-nummer en zet de nieuwe zonder suffix in `zangboekjes`.
  Wacht tot de verplaatsing op de Mac gesynchroniseerd is vóór je de nieuwe
  bestanden met dezelfde naam wegschrijft.
- **Bij elke finale versie hoort een PDF** om naar de klant te sturen, naast de
  .docx in `zangboekjes`, met als naam
  `JJJJ-MM-DD - Zie Ze Zingen zangboekje - Locatie.pdf`
  (bv. `2026-11-07 - Zie Ze Zingen zangboekje - Stadshal.pdf`). De .docx en de
  Google Docs houden hun naamschema (`JJJJ-MM-DD Locatie.docx`). (Uitzondering:
  het Seniorenweek-boekje van 2026-11-17 heeft nog de oudere PDF-naam
  `… - Zie Ze Zingen - Zangboekje - …`; die blijft zo.)
- **Subtitel onder ZIE ZE ZINGEN!** (veld `locatie` in de payload): gebruik de
  titel van het evenement zoals op de website / het Facebook-event of in de
  promotekst in Drive (zoek bv. op "Promo" + locatie), bv.
  `Tedere singalong avond onder de Stadshal`. De bestandsnaam gebruikt de korte
  locatie (`Stadshal`). Maak ze met
  `soffice --headless --convert-to pdf` (Anton moet geïnstalleerd zijn, bv. in
  `~/.fonts`; Calibri wordt dan het maatgelijke Carlito). De vorige PDF gaat mee
  naar `_oud` met hetzelfde `_temp_vN`-nummer als de vorige .docx.
- **Liedteksten** gaan in `APARTE LIEDJESTEKSTEN`. Wordt een liedtekst vervangen,
  hernoem de oude dan met suffix `_oud` (niet verwijderen) en maak een nieuw
  document met dezelfde titel. **Nieuwe liedjesdocumenten zijn
  nooit Google Docs, altijd .docx** (Geertrui, 26/11/2026) (uitzondering: het verzameldocument voor nieuwe liedjes, zie "Nieuwe liedjes in bulk toevoegen"): Claude kan uit een
  Google Doc geen tekst overnemen. Maak het .docx-bestand lokaal, rechtstreeks in
  de gesynchroniseerde map `APARTE LIEDJESTEKSTEN` op de Mac, **niet via de
  Drive-connector** (geen `create_file`, geen HTML-import). Opmaak: titelregel
  "Titel - ARTIEST" vet + onderlijnd, Calibri 14; vette regels = refrein. Neem
  de tekst over uit een bestaand bestand (bv. het boekje-.docx) met een script,
  nooit door hem zelf uit te typen.
- Handmatige aanpassingen die Geertrui in een boekje maakt: lees ze terug, neem
  opmaakwijzigingen op in `generate.js` en tekstwijzigingen in de liedteksten in
  Drive, zodat het volgende boekje ze vanzelf heeft.

### Stap 7 — Repertoire bijwerken (ALTIJD, na elk boekje)

Na elk nieuw of herwerkt boekje houd je **"Alle liedjes van ZZZ.xlsx"** en
**APARTE LIEDJESTEKSTEN** bij (Geertrui, 03/11/2026). Meld daarna altijd welke
liedjes je toevoegde, ook als het er geen zijn.

- **APARTE LIEDJESTEKSTEN**: elk liedje van het boekje moet er een eigen document
  hebben, met als naam exact de liedjesnaam (`Titel - ARTIEST`; documenten op
  `_oud` tellen niet mee). Ontbreekt er een, maak het dan aan met de tekst zoals die
  in het boekje staat (als .docx, zie hierboven; vet = refrein, ook cursief
  overnemen). Wijkt alleen de spelling af (bv. "ANN CHRISTIE" tegenover "ANN
  CHRISTY"), maak dan geen nieuw document maar meld het.
- **Alle liedjes van ZZZ.xlsx** (`REPERTOIRE ZZZ`, tab "Repertoire"): één lijst,
  Titel in kolom F en Artiest in G, gesorteerd op titel. Kolommen A–E zijn
  Geertruis eigen event-kolommen met x'en: blijf eraf. Controleer elk liedje los
  (andere spelling of apostrof telt als aanwezig, bv. "Hallelujah",
  "Knockin' on Heaven's Door", "Nothing Compares 2 U"). Voeg ontbrekende liedjes toe
  als nieuwe rij op de alfabetische plaats volgens de titel, met de titel in
  gewone schrijfwijze en de artiest niet in drukletters. Mash-ups krijgen titel
  `Mashup: Titel A / Titel B` en artiest `A / B`.
- Werk de Excel op XML-niveau bij (sharedStrings + sheet1: rijen hernummeren,
  lege rijen achteraan laten vallen zodat het bereik gelijk blijft), zodat de
  andere tabbladen en de opmaak blijven. Haal het bestand vlak ervoor op via de
  Mac en schrijf het terug met `expectedMtimeMs`. Heeft Geertrui het bestand open
  in Google Sheets, dan kan ze je wijzigingen overschrijven: vraag haar het te
  sluiten, en controleer bij een volgende keer of eerder toegevoegde liedjes er
  nog staan. Hulpscript: `scripts/excel-rijen-invoegen.py`.
- **Dubbels opruimen** (Geertrui, 03/11/2026): in de Excel worden dubbele rijen
  samengevoegd tot één rij, met alle x'en en toonhoogtes van beide rijen. In
  APARTE LIEDJESTEKSTEN mogen `_oud`-documenten weg, en echte kopieën (zelfde
  liedje, zelfde tekst, hoogstens andere opmaak) worden samengevoegd. Hou dan de
  versie met de juiste naam (`Titel - ARTIEST`) en het vette refrein. Mash-ups
  blijven altijd, ook als de losse liedjes apart bestaan. Een andere versie van
  hetzelfde liedje (bv. kort tegenover volledig) laat je staan en meld je. Foute
  spelling in een naam: verbeter ze, of gooi de fout gespelde weg als er al een
  juiste versie is. Bestanden van anderen (Karen, Katia, Rune, Thibault) kan je
  niet verwijderen: zet `_oud` achter hun naam.

## Nieuwe liedjes in bulk toevoegen (verzameldocument)

De zangeres typt nieuwe liedteksten liever in één document (Geertrui,
02/12/2026). Werkwijze:

1. **Verzameldocument maken** in `APARTE LIEDJESTEKSTEN` (enige uitzondering op
   "nooit Google Docs"): één Google Doc, bv. `NIEUWE LIEDJES - verzameldocument`,
   met per liedje een titelregel `Titel - ARTIEST` (vet + onderlijnd, Calibri 14)
   en daaronder `(tekst volgt)`. Maak het met Drive `create_file` (HTML-upload,
   `parentId` = map-id). Bovenaan mag een korte grijze uitleg; alles vóór de
   eerste titelregel wordt bij het splitsen genegeerd.
   **Vormgeving = het zangboekje** (Geertrui, 02/12/2026), zowel in het
   verzameldocument als in de losse .docx: tekst Calibri 14, enkele
   regelafstand (100 %), 0 pt ruimte voor en na elke regel; titelregel Calibri
   14 vet + onderlijnd met 6 pt ruimte erna; elk liedje op een nieuwe pagina
   (pageBreakBefore op de titel); geen achtergrond- of tekstkleur en geen links
   (die komen mee met geplakte webtekst, ruim ze op). Pas dat in de Google Doc
   toe met `updateParagraphStyle`/`updateTextStyle` op indexbereiken uit
   `read_doc` (die wordt als bestand bewaard: reken de bereiken uit met een
   script en stuur alleen indexen, nooit liedtekst). Strofen scheid je met één
   lege regel, nooit twee.
2. **Zoekopdrachten openen** (als Geertrui dat vraagt): per liedje een
   Google-zoekopdracht `<titel> <artiest> lyrics` in een apart tabblad van de
   ingebouwde browser, zodat zij de tekst kan kopiëren.
3. **Teksten komen van Geertrui of de zangeres, niet van Claude**: zij plakken ze
   rechtstreeks in het verzameldocument onder de titelregel. Claude schrijft geen
   songteksten uit, ook niet als ze in de chat geplakt worden; vraag dan om ze in
   het document zelf te plakken. Zet zo nodig zelf al de titelregel
   `Titel - ARTIEST` + een plaatshouder achteraan het document (Docs
   `insertPageBreak` + `insertText` op `endOfSegmentLocation`); is die titel
   niet vet + onderlijnd, maak hem dan vet + onderlijnd in de gedownloade .docx
   vóór het splitsen. Labels zoals `[Chorus]`, `[Verse 1]` mogen
   blijven staan; het script ruimt ze op.
4. **Eerst het verzameldocument opmaken, dan pas splitsen** (Geertrui,
   08/12/2026): zet elk nieuw geplakt liedje in het Google Doc zelf in de
   huisstijl vóór het splitsen: zachte regeleinden worden echte regels
   (`replaceAllText` "\u000b" → "\n" als alleen dat liedje ze heeft), labels,
   websiterommel en Geertruis eigen instructieregels weg, één lege regel tussen
   strofen, eerste refrein vet, letterlijk herhaald refrein → **REFREIN**,
   Calibri 14 / 100 % / 0 pt, titel vet + onderlijnd met 6 pt erna en
   pageBreakBefore. Werk met indexen uit `read_doc` (als bestand bewaard,
   bereiken met een script berekenen), achteraan beginnend.
5. **Splitsen**: haal het document op als .docx met Drive
   `download_file_content` (`exportMimeType` =
   `application/vnd.openxmlformats-officedocument.wordprocessingml.document`; de
   app bewaart het als bestand, de tekst komt niet in de chat). Zet dat bestand op
   de Mac (bv. via `/mnt/project-files/` + `device_commit_files` naar `tmp/`) en
   draai eerst een proef, dan echt:

   ```bash
   python3 scripts/verzameldoc-splitsen.py tmp/verzameldoc.docx "<pad>/APARTE LIEDJESTEKSTEN" --proef
   python3 scripts/verzameldoc-splitsen.py tmp/verzameldoc.docx "<pad>/APARTE LIEDJESTEKSTEN"
   ```

   Het script maakt per titelregel `Titel - ARTIEST.docx` met de opmaak uit het
   document (tabs, vet, cursief) in de vormgeving van het zangboekje (zie
   hierboven; kleuren en links gaan weg), haalt `[labels]` en pagina-einden weg, zet het
   blok onder het eerste refreinlabel (Chorus/Refrein/Refrain) in het vet en kort
   een later identiek refrein in tot **REFREIN**. Liedjes zonder tekst worden
   overgeslagen; een bestaand bestand ook, tenzij `--vervang` (oude wordt
   `_oud`). Het drukt alleen tellingen af.
   Websiterommel die mee geplakt wordt (Genius: "You might also like" met de
   aanbevolen liedjes en artiesten erna, "12 Contributors", "Embed") haalt het
   script zelf weg (Geertrui, 08/12/2026).
   **Strofen nooit afkappen** (Geertrui, 08/12/2026): enkel een refrein dat
   letterlijk hetzelfde terugkomt wordt **REFREIN**; een langer of anders
   eindrefrein en alle andere strofen blijven volledig uitgeschreven.
   Geplakte tekst met zachte regeleinden wordt in losse regels gesplitst. Zonder
   labels zoekt het script de strofe die letterlijk terugkomt als refrein; staat
   er "GEEN refrein gevonden" (vaak: geen lege regels tussen de strofen), vraag
   dan om lege regels of `[Chorus]`-labels in het document en splits dat liedje
   pas daarna.
6. **Hoofdletters (ALTIJD, automatisch na het splitsen)**: elke regel begint
   met een hoofdletter en een losse "i" in Engelse tekst is "I" (zie Stap 4b).
   Bouw voor de nieuwe bestanden een payload (`docx-naar-payload.py`), draai
   `hoofdletter-check.py` en toon Geertrui de fluo-voorbeeld-PDF. Na haar "ja"
   (of als ze het al vroeg): `hoofdletter-docx.py` per bestand, oude met `_oud`.
7. **Nakijken en afronden**: meld per liedje de tellingen, controleer dat de
   bestanden in Drive verschijnen, en doe dan Stap 7 (Excel "Alle liedjes van
   ZZZ.xlsx") voor de nieuwe liedjes. Het verzameldocument zelf blijft staan
   zolang de zangeres er nog in werkt; daarna gaat het naar `_oud` (niet weggooien).

## Kwaliteitscontrole

- De cover toont de volledige liedjeslijst.
- **Liggende pagina** (Geertrui, 04/12/2026): zet `"liggend": true` bij een liedje in
  de payload als het aparte liedjesbestand liggend (landscape) is, bv. Help! met een
  brede tweede kolom. Het liedje krijgt dan een eigen liggende A4-pagina (ook in de
  PDF), loopt zo nodig over 2 liggende pagina's, en het volgende liedje gaat weer
  staand verder. Controleer de oriëntatie van de bronbestanden (`w:orient` in
  `w:pgSz`) vóór het genereren.
- `docx-naar-payload.py` zet een lege regel vóór een alinea met witruimte erboven
  (≥ 200 twips): Google Docs-exports markeren strofen zo in plaats van met lege
  alinea's.
- **Titelblok cover (en "Wie zijn we?")**: de bovenkant van "ZIE ZE ZINGEN!" staat
  gelijk met de bovenkant van de QR-code zelf (niet met het label "INSTAGRAM QR").
  `generate.js` zet het QR-blok daarvoor op `offset: 863424` (EMU vanaf de
  paginabovenkant). Controleer in de PDF (300 dpi) dat de bovenste inktrij van de
  titel en van de QR-code gelijk liggen (Geertrui, 04/12/2026).
- **Subtitel** staat altijd op één regel (te lang voor 25 pt: automatisch kleiner,
  breedte berekend met `assets/anton-breedtes.json`), en de basislijn valt gelijk
  met de onderkant van de QR-code. Gebruik geen vaste (exacte) regelhoogte: die
  knipt de bovenkant van de letters af. De titel staat op enkele regelafstand en
  `subVoor()` geeft witruimte boven de subtitel afhankelijk van de lettergrootte.
- Geen liedje heeft een dubbele titelregel (eenmaal als kop, eenmaal als eerste
  tekstregel) — als dat toch gebeurt, wijkt de eerste regel van de brontekst te
  veel af van de opgegeven `naam`; pas dan zo nodig de `naam` aan zodat hij dichter
  bij de brontekst-titel ligt.
- Een herhaald refrein staat er als kort **REFREIN**, niet als de volledige tekst.
- Elke pagina behalve de eerste en de laatste heeft in de voettekst logo links,
  paginanummer in het midden, QR rechts. De nummering start op 0 (cover), zodat het
  paginanummer overeenkomt met het liedjesnummer. De eerste pagina toont onderaan
  logo + contactgegevens naast elkaar; de cirkel van het logo staat links
  uitgelijnd op de liedjeslijst (onder de "1" van "15."). De laatste "Wie zijn we?"-pagina heeft geen
  voettekst; daar staan "Boek ons" / "Zing mee" links uitgelijnd, met één lege
  regel erboven.
- **Printmarges**: de voettekst (QR + "@ZIEZEZINGEN") moet minstens ~12 mm van de
  onderrand blijven, anders knippen printers hem af. `generate.js` gebruikt daarom
  `footer: 600` (twips). Controleer na het genereren in de PDF dat de inkt op elke
  pagina minstens 10 mm van elke rand blijft (Geertrui, 24/11/2026).
- **Lettergrootte is altijd 14 pt** (standaard sinds 29/10/2026, op vraag van
  Geertrui): de letter wordt NIET meer verkleind. Past een liedje niet op één
  pagina, dan loopt het over 2 pagina's. `generate.js` kiest het pagina-einde zelf
  en meldt het in de uitvoer ("over 2 pagina's, pagina 2 begint met …"). Meld dat
  aan de gebruiker. Het pagina-einde valt altijd tussen twee strofen, en waar
  het kan zo dat pagina 2 begint met REFREIN of een vet refrein. Dat is de
  voorkeur van Geertrui: pagina 1 eindigt op een strofe, pagina 2 start met een
  refrein. Het levert vanzelf haar keuzes voor Stadshal 2026-11-07 op (Suzanne:
  "And you want to travel with him"; Heroes: het laatste oe-oe-blok).
  **Loopt een liedje verder op de volgende pagina, dan staat onderaan pagina 1
  een vette `>>`** (Geertrui, 02/11/2026, Gruut 3). Die staat op een eigen regel
  net onder de laatste regel van pagina 1, op de plaats van de lege regel vóór het
  pagina-einde. `generate.js` zet hem er zelf bij, ook bij een gekozen
  `nieuwePaginaBij`.
  Een ander pagina-einde kies je in de payload met `"nieuwePaginaBij": "<tekst van die
  regel>"` (eerste regel die die tekst bevat; `"REFREIN#2"` = de 2e regel met
  REFREIN). Enkel als Geertrui er expliciet om vraagt: `"lettergrootte": <pt>`
  zet een andere vaste grootte, `"verkleinen": true` verkleint tot het op één
  pagina past. Bij meer dan 16 liedjes wordt de liedjeslijst op de
  cover kleiner zodat ze op de eerste pagina past. Controleer na het genereren dat
  het aantal pagina's = aantal liedjes + 2 + het aantal liedjes over 2 pagina's is.
- **Uitlijning en opmaak = de aparte liedtekst** (Geertrui, 02/12/2026): vergelijk
  na het genereren per liedje de woorden en hun opmaak (vet/cursief) in het
  boekje-.docx met het bronbestand in APARTE LIEDJESTEKSTEN (het enige verschil
  mag de `>>` bij een pagina-einde zijn), en bekijk de pagina's met een tweede
  kolom in de PDF: die kolom moet recht staan.
- De eerste liedregel staat er altijd, ook als ze op de titel lijkt
  ("Meisjes!", "Kom van dat dak af"). Enkel een echte titelregel (kop, of
  "13. Titel - ARTIEST") wordt weggelaten.
