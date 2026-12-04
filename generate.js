// Losse versie van ../../routes/generate.js: zelfde opmaak (blauwdruk-stijl),
// maar zonder Express/Google — de aanroeper (de Claude-skill) heeft de
// liedjesteksten al via de Drive-connector opgehaald en geeft ze als platte
// tekst mee. Zie SKILL.md voor de volledige workflow.
//
// Gebruik als CLI: node generate.js payload.json output.docx
// payload.json: { "locatie": "...", "datum": "JJJJ-MM-DD", "songs": [{ "naam": "...", "lyrics": "..." }] }

const fs = require('fs');
const path = require('path');
const { normalizeRefrein, stripLeadingTitleLine, getLineStyle, lyricsToLines } = require('./lib/songFormatting');

const {
  Document, Packer, Paragraph, TextRun, UnderlineType, Tab, TabStopType,
  ImageRun, Table, TableRow, TableCell, WidthType, BorderStyle, AlignmentType, Footer, PageNumber,
  CharacterSet, PageOrientation, TextWrappingType, TextWrappingSide, SectionType,
  HorizontalPositionRelativeFrom, HorizontalPositionAlign, VerticalPositionRelativeFrom,
} = require('docx');

const ASSETS = path.join(__dirname, 'assets');
const logoBuffer     = fs.readFileSync(path.join(ASSETS, 'docx-logo.png'));
const logoLinksBuffer = fs.readFileSync(path.join(ASSETS, 'docx-logo-links.png')); // zonder transparante rand links
const LOGO_W = 607, LOGO_LINKS_W = 507;
const qrTitleBuffer  = fs.readFileSync(path.join(ASSETS, 'docx-qr-titel.png'));
const qrFooterBuffer = fs.readFileSync(path.join(ASSETS, 'docx-qr-voet.png'));
const antonBuffer    = fs.readFileSync(path.join(ASSETS, 'Anton-Regular.ttf'));

// ─── Hulpfuncties voor opmaak (identiek aan de webapp) ────────────────────────

function line(runs, keepNext = false, pageBreakBefore = false, tabStop = null) {
  return new Paragraph({
    ...(tabStop ? { tabStops: [{ type: TabStopType.LEFT, position: tabStop }] } : {}),
    spacing: { before: 0, after: 0, line: 240, lineRule: 'auto' },
    ...(keepNext ? { keepNext: true } : {}),
    ...(pageBreakBefore ? { pageBreakBefore: true } : {}),
    // Bij verkleinde tekst ook de alineamarkering verkleinen, anders bepaalt die
    // (standaard 12 pt) de regelhoogte en past het liedje nog niet op één pagina.
    ...(SZ !== 28 ? { run: { size: SZ, font: 'Calibri' } } : {}),
    children: runs,
  });
}
// Lettergrootte (half-punten) van de liedtekst. Standaard 28 (= 14 pt) voor alle
// liedjes; enkel verkleind als de payload dat vraagt (zie passendeGrootte).
let SZ = 28;
function t(text, brk) { return new TextRun({ text, font: 'Calibri', size: SZ, break: brk }); }
function bold(text, brk) { return new TextRun({ text, font: 'Calibri', size: SZ, bold: true, break: brk }); }
function italic(text, brk) { return new TextRun({ text, font: 'Calibri', size: SZ, italics: true, break: brk }); }
function boldItalic(text, brk) { return new TextRun({ text, font: 'Calibri', size: SZ, bold: true, italics: true, break: brk }); }

// Elk liedje moet op één pagina passen, zodat paginanummer = liedjesnummer blijft.
// Rekenwijze: beschikbare hoogte voor de tekst ≈ 660 pt (A4 min marges en voettekst);
// een regel Calibri is ~1,22 × de lettergrootte hoog; op 14 pt passen ~68 tekens op
// een regel (bij kleinere letters evenredig meer). Kies de grootste grootte
// (14 → 9 pt) waarbij alles past.
const HOOGTE_PT = 660, TEKENS_14PT = 68, KOP_PT = 14 * 1.22 + 6;
const HOOGTE_PT_STAAND = HOOGTE_PT, TEKENS_STAAND = TEKENS_14PT;
function passendeGrootte(naam, lines) {
  for (const sz of [28, 26, 24, 22, 21, 20, 19, 18]) {
    const pt = sz / 2, regelhoogte = pt * 1.22, breedte = TEKENS_14PT * 28 / sz;
    const regels = lines.reduce((n, l) => n + l.text.split('\v')
      .reduce((m, seg) => m + Math.max(1, Math.ceil(seg.length / breedte)), 0), 0);
    if (KOP_PT * Math.ceil(naam.length / TEKENS_14PT) + regels * regelhoogte <= HOOGTE_PT) return sz;
  }
  return 18;
}

// Standaard staat alles op 14 pt (Geertrui, 29/10/2026). Past een liedje niet op één
// pagina, dan loopt het over 2 pagina's. Het pagina-einde komt dan tussen twee
// strofen, liefst zo dat pagina 2 begint met REFREIN of een vet refrein; anders bij
// de laatste strofe die nog op pagina 1 past. Geeft de index van de eerste regel
// van pagina 2 terug, of -1 als alles op één pagina past.
function automatischPaginaEinde(naam, lines, liggend = false) {
  // liggende A4: ~250 pt minder hoogte, ~55% meer tekens per regel
  const HOOGTE_PT = liggend ? 440 : HOOGTE_PT_STAAND, TEKENS_14PT = liggend ? 105 : TEKENS_STAAND;
  const regelhoogte = 14 * 1.22;
  const hoogte = (l) => l.text.split('\v').reduce((m, seg) => m + Math.max(1, Math.ceil(seg.length / TEKENS_14PT)), 0) * regelhoogte;
  let gebruikt = KOP_PT * Math.ceil(naam.length / TEKENS_14PT);
  const totaal = gebruikt + lines.reduce((n, l) => n + hoogte(l), 0);
  if (totaal <= HOOGTE_PT) return -1;
  let laatste = -1, laatsteRefrein = -1;
  for (let k = 0; k < lines.length; k++) {
    const strofeStart = k > 0 && !lines[k - 1].text.trim() && !!lines[k].text.trim();
    // de lege regel vóór het pagina-einde valt weg, dus tel tot en met k-2
    // de lege regel vóór het pagina-einde wordt de ">>"-regel, dus die telt mee
    if (strofeStart && gebruikt <= HOOGTE_PT) {
      laatste = k;
      const isRefrein = !!normalizeRefrein(lines[k].text.replace(/\v/g, ' ')) || getLineStyle(lines[k].para).isBold;
      if (isRefrein) laatsteRefrein = k;
    }
    gebruikt += hoogte(lines[k]);
  }
  // REFREIN-start enkel kiezen als pagina 1 dan nog redelijk gevuld is (≥ 60%)
  const kies = laatsteRefrein > 0 && laatsteRefrein >= laatste * 0.6 ? laatsteRefrein : laatste;
  return kies;
}
function empty() { return line([t('')]); }

function songHeading(text, { pageBreakBefore = false } = {}) {
  return new Paragraph({
    pageBreakBefore,
    spacing: { before: 0, after: 120, line: 240, lineRule: 'auto' },
    children: [new TextRun({ text, bold: true, font: 'Calibri', size: 28, underline: { type: UnderlineType.SINGLE } })],
  });
}
function tocEntry(text, first, { size = 28, before = 120 } = {}) {
  return new Paragraph({
    spacing: { before: first ? 0 : before, after: 0, line: 240, lineRule: 'auto' },
    children: [new TextRun({ text, font: 'Calibri', size })],
  });
}
// Liedjeslijst op de cover moet op de eerste pagina passen: bij veel liedjes
// kleiner en dichter op elkaar (tot 16 liedjes: 14 pt, zoals altijd).
function tocOpmaak(aantal) {
  if (aantal <= 16) return { size: 28, before: 120, lege: 2 };
  if (aantal <= 22) return { size: 24, before: 60, lege: 1 };
  return { size: 20, before: 40, lege: 1 };
}

function anton(text, size, opts = {}) {
  return new TextRun({ text, font: 'Anton', size, ...opts });
}

// Subtitel onder ZIE ZE ZINGEN! staat altijd op één regel, links van het
// QR-blok: is hij te lang voor 25 pt, dan wordt hij kleiner. De onderkant
// (basislijn) valt gelijk met de onderkant van de QR-code; dat regelt de
// titel op enkele regelafstand + witruimte (subVoor) erboven (geen vaste
// regelhoogte: die knipt de bovenkant van de letters af) (Geertrui, 04/12/2026).
const ANTON_BREEDTES = JSON.parse(fs.readFileSync(path.join(ASSETS, 'anton-breedtes.json'), 'utf8'));
const SUB_MAX_HP = 50;          // 25 pt (halve punten)
const SUB_RUIMTE = Number(process.env.SUB_RUIMTE || 6400); // twips naast het QR-blok
// witruimte boven de subtitel (twips): kleinere letter = lagere regel = meer witruimte
const subVoor = (hp) => Math.max(0, Math.round(603 - 11.2 * hp));
const TITEL_LINE = Number(process.env.TITEL_LINE || 240);
function antonBreedteTwips(text, halfPts) {
  const em = [...text].reduce((t, c) => t + (ANTON_BREEDTES.breedtes[c] ?? 1100), 0) / ANTON_BREEDTES.unitsPerEm;
  return em * (halfPts / 2) * 20;
}
function subtitelGrootte(text) {
  let hp = SUB_MAX_HP;
  while (hp > 24 && antonBreedteTwips(text, hp) > SUB_RUIMTE) hp -= 1;
  return hp;
}

function titleBlock(subtitle, { pageBreakBefore = false } = {}) {
  return [
    new Paragraph({
      pageBreakBefore,
      spacing: { before: 0, after: 0, line: TITEL_LINE, lineRule: 'auto' },
      children: [
        anton('ZIE ZE ZINGEN!', 112, { bold: true }),
        new ImageRun({
          data: qrTitleBuffer,
          transformation: { width: 150, height: 190 },
          floating: {
            horizontalPosition: { relative: HorizontalPositionRelativeFrom.MARGIN, align: HorizontalPositionAlign.RIGHT },
            verticalPosition: { relative: VerticalPositionRelativeFrom.PAGE, offset: 863424 },
            wrap: { type: TextWrappingType.SQUARE, side: TextWrappingSide.BOTH_SIDES },
            allowOverlap: true,
            lockAnchor: true,
            behindDocument: false,
          },
        }),
      ],
    }),
    new Paragraph({
      spacing: { before: subVoor(subtitelGrootte(subtitle)), after: 0, line: 240, lineRule: 'auto' },
      children: [anton(subtitle, subtitelGrootte(subtitle))],
    }),
  ];
}

const noBorder = { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' };
const noBorders = { top: noBorder, bottom: noBorder, left: noBorder, right: noBorder };
const TEXT_WIDTH = 8930;

function footerTable(columnWidths, cells, { alignment } = {}) {
  const width = columnWidths.reduce((a, b) => a + b, 0);
  return new Table({
    columnWidths,
    width: { size: width, type: WidthType.DXA },
    ...(alignment ? { alignment } : {}),
    layout: 'fixed',
    margins: { top: 0, bottom: 0, left: 0, right: 0 },
    borders: { ...noBorders, insideHorizontal: noBorder, insideVertical: noBorder },
    rows: [new TableRow({
      children: cells.map((children, i) => new TableCell({
        width: { size: columnWidths[i], type: WidthType.DXA }, borders: noBorders, verticalAlign: 'center', children,
      })),
    })],
  });
}

function pageNumberParagraph(alignment = AlignmentType.CENTER) {
  return new Paragraph({
    alignment,
    spacing: { before: 0, after: 0 },
    children: [new TextRun({ children: [PageNumber.CURRENT], font: 'Calibri', size: 28 })],
  });
}
function logoParagraph(px, alignment = AlignmentType.CENTER) {
  return new Paragraph({
    alignment,
    spacing: { before: 0, after: 0 },
    children: [new ImageRun({ data: logoBuffer, transformation: { width: px, height: px } })],
  });
}
function contactParagraphs(alignment = AlignmentType.LEFT) {
  const row = (label, value) => new Paragraph({
    alignment,
    spacing: { before: 0, after: 0, line: 276, lineRule: 'auto' },
    children: [anton(`${label}  ${value}`, 36)],
  });
  return [row('Boek ons :', 'info@ziezezingen.be'), row('Zing mee:', 'ziezezingen.be/events')];
}
// Logo en contactgegevens naast elkaar (zoals de blauwdruk), als geheel gecentreerd.
function logoAndContact(px) {
  // Eerste pagina: de cirkel van het logo staat links uitgelijnd op de
  // liedjeslijst (zelfde lijn als de "1" van "15."). Daarvoor een versie van het
  // logo zonder de transparante rand links (100 van 607 px), links uitgelijnd;
  // even groot en op dezelfde hoogte als voorheen.
  const breedte = Math.round(px * LOGO_LINKS_W / LOGO_W);
  const logo = new Paragraph({
    alignment: AlignmentType.LEFT,
    spacing: { before: 0, after: 0 },
    children: [new ImageRun({ data: logoLinksBuffer, transformation: { width: breedte, height: px } })],
  });
  return [footerTable([2800, 5430], [[logo], contactParagraphs()])];
}
function firstPageFooter() { return new Footer({ children: logoAndContact(165) }); }
function songFooter(breedte = TEXT_WIDTH) {
  const midden = breedte - 2111 - 2819;
  return new Footer({
    children: [footerTable([2111, midden, 2819], [
      // Logo links, paginanummer in het midden, QR rechts.
      [logoParagraph(115, AlignmentType.LEFT)],
      [pageNumberParagraph(AlignmentType.CENTER)],
      [new Paragraph({
        alignment: AlignmentType.RIGHT,
        spacing: { before: 0, after: 0 },
        children: [new ImageRun({ data: qrFooterBuffer, transformation: { width: 83, height: 100 } })],
      })],
    ])],
  });
}

// Tweede kolom (backing vocals, echo's) staat in de liedtekst na één of meer
// tabs (Geertrui, 02/12/2026). De bron is opgemaakt in een andere letter en
// breedte, dus het aantal tabs per regel klopt hier niet meer. Daarom wordt elke
// reeks tabs één tab, en springen alle regels van het liedje naar dezelfde
// tabstop: net rechts van het langste linkerdeel, zodat de kolom recht staat.
const TEKSTBREEDTE_STAAND = 11906 - 1842 - 1134;        // twips tussen de marges
const TEKSTBREEDTE_LIGGEND = 16838 - 1842 - 1134;
let TEKSTBREEDTE = TEKSTBREEDTE_STAAND;                 // per liedje gezet
function tekstBreedte(text, sz, isBold) {                // ruwe schatting in twips
  return Math.ceil(text.length * sz * (isBold ? 5.6 : 5.3));
}
function kolomTabstop(lines) {
  let links = 0, rechts = 0, bron = 0;
  for (const l of lines) {
    if (!l.text.includes('\t')) continue;
    // Waar de kolom in de bron ongeveer stond (Google Docs: tabstops om de 720
    // twips, letter ~11 pt), herschaald naar onze lettergrootte. Zo blijft een
    // ruimere tussenruimte (bv. "Help!      I need somebody") ook hier ruim.
    const m = l.text.match(/^([^\t]*)(\t+)/);
    if (m) bron = Math.max(bron, (Math.floor(m[1].length * 22 * 5.3 / 720) + m[2].length) * 720 * SZ / 22);
    const [a, ...rest] = l.text.replace(/[ \t]*\t[ \t]*/g, '\t').split('\t');
    const vet = (l.runs || []).some(r => r.bold) || getLineStyle(l.para).isBold;
    links = Math.max(links, tekstBreedte(a.trimEnd(), SZ, vet));
    rechts = Math.max(rechts, tekstBreedte(rest.join(' ').trim(), SZ, vet));
  }
  if (!links) return null;
  let pos = Math.ceil(Math.max(links + 360, bron) / 180) * 180;
  if (pos + rechts > TEKSTBREEDTE) pos = Math.max(links + 180, TEKSTBREEDTE - rechts);
  return pos;
}
// Runs voor één regel: opmaak per stukje (deels vette regels), tabs en zachte
// regeleinden (\v) blijven behouden.
function regelRuns(l, lineBold, lineItalic) {
  const stukken = (l.runs && l.runs.length) ? l.runs : [{ text: l.text, bold: lineBold, italic: lineItalic }];
  const out = [];
  let eersteSeg = true;
  stukken.forEach(st => {
    st.text.split('\v').forEach((seg, si) => {
      // tabs met spaties ertussen ("\t\t   \t") tellen als één tab (Geertrui, 04/12/2026)
      const delen = seg.replace(/[ \t]*\t[ \t]*/g, '\t').split('\t');
      delen.forEach((deel, di) => {
        // ⟦…⟧ = fluo-markering (voorbeeld van de hoofdlettercontrole, zie SKILL.md)
        const brokken = deel.split(/(⟦[^⟧]*⟧)/).filter(Boolean);
        if (!brokken.length) brokken.push('');
        brokken.forEach((brok, bi) => {
          const fluo = brok.startsWith('⟦');
          const tekst = fluo ? brok.slice(1, -1) : brok;
          const children = [];
          // tab niet mee markeren: aparte run vóór een fluo-stuk
          if (di > 0 && bi === 0 && fluo) out.push(new TextRun({ children: [new Tab()], font: 'Calibri', size: SZ }));
          else if (di > 0 && bi === 0) children.push(new Tab());
          if (tekst) children.push(tekst);
          if (!children.length && !(si > 0)) return;
          out.push(new TextRun({ children, font: 'Calibri', size: SZ, bold: !!st.bold, italics: !!st.italic,
            ...(fluo ? { highlight: 'yellow' } : {}),
            ...(si > 0 && di === 0 && bi === 0 ? { break: 1 } : {}) }));
        });
      });
    });
  });
  return out;
}

function docLinesToParagraphs(lines, { strofenBijeen = false, nieuwePaginaBij = null, breukIndex = -1 } = {}) {
  const paragraphs = [];
  const tabStop = kolomTabstop(lines);
  // nieuwePaginaBij: tekst van de regel waarmee de 2e pagina moet beginnen
  // (de eerste regel die deze tekst bevat krijgt een pagina-einde ervoor).
  const plain = (x) => x.replace(/\*/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
  // Eindigt de tekst op "#N" (bv. "REFREIN#2"), dan telt de N-de regel die de tekst bevat.
  let breukIdx = breukIndex;
  if (nieuwePaginaBij) {
    const m = nieuwePaginaBij.match(/^(.*?)\s*#(\d+)$/);
    const zoek = plain(m ? m[1] : nieuwePaginaBij);
    let nodig = m ? parseInt(m[2], 10) : 1;
    breukIdx = lines.findIndex(l => plain(l.text).includes(zoek) && --nodig === 0);
  }
  if (nieuwePaginaBij && breukIdx < 0) console.log(`  WAARSCHUWING: regel "${nieuwePaginaBij}" niet gevonden voor pagina-einde`);
  for (let k = 0; k < lines.length; k++) {
    const { text, style, para } = lines[k];
    // Loopt een liedje over 2 pagina's: hou elke strofe bij elkaar (pagina-einde
    // alleen tussen strofen) door elke regel aan de volgende te koppelen.
    const keep = strofenBijeen && !!text.trim() && k + 1 < lines.length && !!lines[k + 1].text.trim();
    // Loopt het liedje verder op de volgende pagina, dan komt er onderaan pagina 1
    // een vette ">>" (Geertrui, 02/11/2026). Die vervangt de lege regel vóór het
    // pagina-einde; staat daar geen lege regel, dan komt ">>" net vóór het einde.
    if (breukIdx > 0 && k === breukIdx - 1 && !text.trim()) { paragraphs.push(line([bold('>>')])); continue; }
    if (breukIdx > 0 && k === breukIdx && (k === 0 || !!lines[k - 1].text.trim())) paragraphs.push(line([bold('>>')]));
    const br = k === breukIdx;
    if (!text.trim() && style === 'NORMAL_TEXT') { paragraphs.push(empty()); continue; }

    const refreinText = normalizeRefrein(text.replace(/\v/g, ' '));
    if (refreinText) { paragraphs.push(line([bold(refreinText)], keep, br)); continue; }

    const { isBold, isItalic } = getLineStyle(para);

    if (style === 'HEADING_1' || style === 'HEADING_2') {
      paragraphs.push(songHeading(text.replace(/\v/g, ' ')));
    } else {
      const lines_ = lines[k];
      const gemengd = lines_.runs && new Set(lines_.runs.map(r => `${r.bold}${r.italic}`)).size > 1;
      if (gemengd || text.includes('\t') || text.includes('⟦')) {
        paragraphs.push(line(regelRuns(lines_, isBold, isItalic), keep, br, text.includes('\t') ? tabStop : null));
      } else {
        const styleFn = isBold && isItalic ? boldItalic : isBold ? bold : isItalic ? italic : t;
        const segments = text.split('\v');
        const runs = segments.map((seg, i) => styleFn(seg, i > 0 ? 1 : undefined));
        paragraphs.push(line(runs, keep, br));
      }
    }
  }
  return paragraphs;
}

const WIE_ZIJN_WE_TEKST = [
  'Zie Ze Zingen is het samenzang collectief van Geertrui Coppens en Jasper De Mulder.',
  "Onze samenzang concerten zijn verbindende programmaties op festivals, in concertzalen en culturele centra. Met humor en een reeks uitgekiende zangtechnieken zorgen wij als 'zangopzwepers' voor magie: we transformeren elk publiek in een verbluffend, meerstemmig koor. Hierdoor ontstaat een wonderlijke samenhorigheid tussen volstrekt onbekenden. De lage instapdrempel en hoge wow-factor zorgen keer op keer voor kippenvel.",
  'Kunstencentrum VIERNULVIER in Gent is een van onze vaste partners. De afgelopen jaren gaven we concerten en workshops in een twintigtal culturele centra. Ook Trefpunt ziet ons graag jaarlijks terugkomen op de Gentse Feesten, waar honderden mensen uitkijken naar de speelse singalong avonden. In de donkere maanden brengen we dan weer troost met serene samenzangconcerten op begraafplaatsen, in concertzalen of ontwijde kerken.',
  'Daarnaast zetten we ons steeds vaker in met inclusieve projecten. Zo brengen we mensen samen via samenzang concerten met OKAN-klassen, volwassen anderstaligen, bewoners van woonzorgcentra en mensen met (jong)dementie.',
  'Bij Zie Ze Zingen koesteren we klein en groot. Massale samenzang geeft ons keer op keer een kick. Kleine singalongs schenken ons de voldoening van diepmenselijk contact.',
];

function wieZijnWe() {
  return [
    ...titleBlock('Wie zijn we?', { pageBreakBefore: false }),
    ...WIE_ZIJN_WE_TEKST.map((text, i) => new Paragraph({
      spacing: { before: i === 0 ? 240 : 0, after: 180, line: 276, lineRule: 'auto' },
      children: [t(text)],
    })),
    // Lege regel (Calibri 14) tussen de tekst en de contactgegevens, die links uitgelijnd staan.
    new Paragraph({ spacing: { before: 0, after: 180, line: 276, lineRule: 'auto' }, children: [t('')] }),
    ...contactParagraphs(AlignmentType.LEFT),
  ];
}

// ─── Hoofdfunctie ──────────────────────────────────────────────────────────────

async function genereerZangboekje({ locatie, datum, songs }) {
  if (!locatie || !datum || !songs?.length) {
    throw new Error('locatie, datum en minstens 1 liedje zijn verplicht.');
  }

  const d = new Date(datum);
  const datumNL = Number.isNaN(d.getTime())
    ? datum
    : `${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getFullYear()).slice(-2)}`;

  // Bij mash-ups staan de artiesten NIET in het boekje (inhoudstafel en kop): enkel
  // "Mashup: Titel A / Titel B" (Geertrui, 29/10/2026). De Drive-naam blijft volledig.
  const toonNaam = (naam) => /^\s*mash[\s-]*up\b/i.test(naam) ? naam.replace(/\s[-–—]\s.*$/, '').trim() : naam;
  const songData = songs.map(s => ({ naam: s.naam, titel: toonNaam(s.naam), lines: lyricsToLines(s.lyrics || ''), vast: s.lettergrootte, verkleinen: !!s.verkleinen, breuk: s.nieuwePaginaBij, liggend: !!s.liggend }));

  const children = [];
  const toc = tocOpmaak(songData.length);
  children.push(...titleBlock(`${locatie} - ${datumNL}`));
  for (let k = 0; k < toc.lege; k++) children.push(empty());
  songData.forEach((song, i) => children.push(tocEntry(`${i + 1}. ${song.titel}`, i === 0, toc)));

  // Een liedje met "liggend": true (bv. Help! met een brede tweede kolom) krijgt
  // een eigen liggende A4-pagina; het liedje erna gaat weer staand verder
  // (Geertrui, 04/12/2026). Elk stuk wordt een eigen sectie.
  const secties = [{ liggend: false, children }];
  songData.forEach((song, i) => {
    const vorige = secties[secties.length - 1];
    if (song.liggend || vorige.liggend) secties.push({ liggend: song.liggend, children: [] });
    const doel = secties[secties.length - 1].children;
    const nieuweSectie = doel.length === 0;
    const lines = song.lines.length ? stripLeadingTitleLine(song.naam, song.lines) : [];
    while (lines.length && !lines[lines.length - 1].text.trim()) lines.pop(); // lege regels op het einde tellen niet
    // Standaard 14 pt. "lettergrootte" in de payload (in pt) zet een andere grootte
    // vast; "verkleinen": true laat het liedje verkleinen tot het op één pagina past.
    const kop = `${i + 1}. ${song.titel}`;
    SZ = song.vast ? Math.round(song.vast * 2) : song.verkleinen ? passendeGrootte(kop, lines) : 28;
    if (SZ !== 28) console.log(`  (${kop}: ${SZ / 2} pt)`);
    const auto = SZ === 28 && !song.breuk ? automatischPaginaEinde(kop, lines, song.liggend) : -1;
    if (auto > 0) console.log(`  (${kop}: over 2 pagina's, pagina 2 begint met "${lines[auto].text.slice(0, 40)}")`);
    if (song.liggend) console.log(`  (${kop}: liggende pagina)`);
    TEKSTBREEDTE = song.liggend ? TEKSTBREEDTE_LIGGEND : TEKSTBREEDTE_STAAND;
    doel.push(songHeading(kop, { pageBreakBefore: !nieuweSectie }));
    doel.push(...docLinesToParagraphs(lines, { strofenBijeen: SZ === 28 || !!song.vast, nieuwePaginaBij: song.breuk, breukIndex: auto }));
    SZ = 28;
    TEKSTBREEDTE = TEKSTBREEDTE_STAAND;
  });

  const wieChildren = wieZijnWe();

  const pageProps = {
    page: {
      size: { width: 11906, height: 16838 },
      margin: { top: 1417, right: 1134, bottom: 1134, left: 1842, footer: 600 },
      pageNumbers: { start: 0 },
    },
  };
  const wieProps = {
    type: SectionType.NEXT_PAGE,
    page: {
      size: { width: 11906, height: 16838 },
      margin: { top: 1417, right: 1134, bottom: 1134, left: 1842, footer: 600 },
    },
  };

  const doc = new Document({
    fonts: [{ name: 'Anton', data: antonBuffer, characterSet: CharacterSet.ANSI }],
    styles: { default: { document: { run: { font: 'Calibri', size: 24 } } } },
    sections: [
      {
        properties: { ...pageProps, titlePage: true },
        footers: { first: firstPageFooter(), default: songFooter() },
        children,
      },
      ...secties.slice(1).map(sec => ({
        properties: {
          type: SectionType.NEXT_PAGE,
          page: {
            size: sec.liggend
              ? { width: 11906, height: 16838, orientation: PageOrientation.LANDSCAPE }
              : { width: 11906, height: 16838 },
            margin: { top: 1417, right: 1134, bottom: 1134, left: 1842, footer: 600 },
          },
        },
        footers: { default: songFooter(sec.liggend ? 16838 - 1842 - 1134 : TEXT_WIDTH) },
        children: sec.children,
      })),
      {
        properties: wieProps,
        footers: { default: new Footer({ children: [new Paragraph({ children: [] })] }) },
        children: wieChildren,
      },
    ],
  });

  return Packer.toBuffer(doc);
}

module.exports = { genereerZangboekje };

// ─── CLI ────────────────────────────────────────────────────────────────────

if (require.main === module) {
  const [payloadPath, outputPath, uploadArg] = process.argv.slice(2);
  if (!payloadPath || !outputPath) {
    console.error('Gebruik: node generate.js payload.json output.docx');
    process.exit(1);
  }
  const payload = JSON.parse(fs.readFileSync(payloadPath, 'utf-8'));
  genereerZangboekje(payload)
    .then(buffer => {
      fs.writeFileSync(outputPath, buffer);
      console.log(`OK: ${outputPath} (${Math.round(buffer.length / 1024)} KB, ${payload.songs.length} liedjes)`);

      // Optioneel: kopieer het resultaat naar een map die door Google Drive voor
      // desktop gesynchroniseerd wordt = "direct uploaden naar Drive".
      // Map via 3e argument, env ZANGBOEKJE_UPLOADMAP of het bestand uploadmap.txt.
      let uploadMap = uploadArg || process.env.ZANGBOEKJE_UPLOADMAP;
      const cfg = path.join(__dirname, 'uploadmap.txt');
      if (!uploadMap && fs.existsSync(cfg)) uploadMap = fs.readFileSync(cfg, 'utf-8').trim();
      if (uploadMap) {
        if (!fs.existsSync(uploadMap)) {
          console.error(`WAARSCHUWING: uploadmap bestaat niet: ${uploadMap} (niet gekopieerd)`);
        } else {
          const target = path.join(uploadMap, path.basename(outputPath));
          fs.copyFileSync(outputPath, target);
          console.log(`GEKOPIEERD NAAR DRIVE-MAP: ${target}`);
        }
      }
    })
    .catch(err => {
      console.error('FOUT:', err.message);
      process.exit(1);
    });
}
