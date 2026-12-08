#!/usr/bin/env python3
"""Splits een verzameldocument (.docx-export van de Google Doc) in losse liedbestanden.

Gebruik:
  python3 scripts/verzameldoc-splitsen.py <verzameldoc.docx> <doelmap> [--vervang] [--proef]

- Een liedje begint bij elke titelregel "Titel - ARTIEST" die volledig vet +
  onderlijnd is. Alles vóór de eerste titelregel (uitleg) valt weg.
- Elk liedje wordt "<doelmap>/Titel - ARTIEST.docx" ('/' in de naam wordt ' + '),
  met dezelfde opmaak als in het verzameldocument (tabs, vet, cursief, lettertype).
- Labels als [Chorus], [Verse 1] (een regel die volledig tussen [] staat) worden
  verwijderd. Het blok onder het eerste soort refreinlabel (Chorus/Refrein/Refrain)
  wordt vet; een later blok met exact dezelfde tekst wordt ingekort tot "REFREIN"
  (vet). Andere herhaalde stukken blijven gewone tekst.
- Zonder labels geldt de strofe (min. 2 regels) die het vaakst letterlijk
  terugkomt als refrein. Zachte regeleinden (geplakte tekst) worden losse regels.
- Vormgeving zoals het zangboekje: Calibri 14, enkele regelafstand, geen ruimte
  voor/na de regels, titel 6 pt ruimte erna.
- Pagina-einden vallen weg; lege regels aan begin/einde ook; nooit 2 lege na elkaar.
- Liedjes zonder tekst (leeg of "(tekst volgt)") worden overgeslagen.
- Bestaat het doelbestand al: overslaan, tenzij --vervang (dan wordt het oude
  hernoemd naar "... _oud.docx", nooit verwijderd).
- --proef: niets schrijven, alleen tonen wat er zou gebeuren.
Het script drukt alleen namen en tellingen af, nooit de liedtekst zelf.
"""
import sys, os, re, zipfile, html

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
REFREIN_LABELS = ('chorus', 'refrein', 'refrain')

def ptext(p):
    out = []
    for tok in re.findall(r'<w:t[^>]*>[^<]*</w:t>|<w:tab/>', p):
        out.append('\t' if tok == '<w:tab/>' else html.unescape(re.sub(r'<[^>]+>', '', tok)))
    return ''.join(out)

def on(rpr, tag):
    m = re.search(r'<w:%s(?:\s+w:val="([^"]*)")?\s*/>' % tag, rpr or '')
    return bool(m) and m.group(1) not in ('0', 'false', 'off', 'none')

def is_title(p):
    txt = ptext(p).strip()
    if ' - ' not in txt:
        return False
    runs = [r for r in re.findall(r'<w:r[ >].*?</w:r>', p, re.S) if ptext(r).strip()]
    if not runs:
        return False
    for r in runs:
        m = re.search(r'<w:rPr>.*?</w:rPr>', r, re.S)
        rpr = m.group(0) if m else ''
        if not (on(rpr, 'b') and on(rpr, 'u')):
            return False
    return True

def split_br(p):
    """Splits een alinea met zachte regeleinden (Shift+Enter of geplakte tekst) in losse alinea's."""
    p = re.sub(r'<w:br\s+w:type="page"\s*/>', '', p)
    if not re.search(r'<w:br(?:\s[^>]*)?/>', p):
        return [p]
    m = re.match(r'(<w:p(?:\s[^>]*)?>)(\s*<w:pPr>.*?</w:pPr>)?(.*)</w:p>$', p, re.S)
    open_, ppr, inner = m.group(1), m.group(2) or '', m.group(3)
    lines = [[]]
    for r in re.findall(r'<w:r[ >].*?</w:r>|<w:r/>', inner, re.S):
        rm = re.match(r'(<w:r(?:\s[^>]*)?>)(\s*<w:rPr>.*?</w:rPr>)?(.*)</w:r>$', r, re.S)
        if not rm:
            continue
        ropen, rpr, rin = rm.group(1), rm.group(2) or '', rm.group(3)
        parts = re.split(r'<w:br(?:\s[^>]*)?/>', rin)
        for i, part in enumerate(parts):
            if i:
                lines.append([])
            if part.strip():
                lines[-1].append(ropen + rpr + part + '</w:r>')
    return [open_ + ppr + ''.join(l) + '</w:p>' for l in lines]

def huisstijl(p, after=0):
    """Zelfde vormgeving als het zangboekje: enkele regelafstand, geen ruimte
    voor/na (titel: 6 pt na), Calibri 14 (sz 28)."""
    sp = '<w:spacing w:before="0" w:after="%d" w:line="240" w:lineRule="auto"/>' % after
    m = re.match(r'(<w:p(?:\s[^>]*)?>)(\s*<w:pPr>.*?</w:pPr>)?(.*)$', p, re.S)
    if p == '<w:p/>' or not m:
        return '<w:p><w:pPr>%s</w:pPr></w:p>' % sp
    open_, ppr, rest = m.group(1), m.group(2), m.group(3)
    if ppr:
        ppr = re.sub(r'<w:spacing[^>]*/>', '', ppr)
        ppr = ppr.replace('<w:pPr>', '<w:pPr>' + sp, 1)
    else:
        ppr = '<w:pPr>%s</w:pPr>' % sp
    def run(r):
        r = re.sub(r'<w:sz(?:Cs)?\s[^>]*/>', '', r)
        r = re.sub(r'<w:rFonts[^>]*/>', '', r)
        f = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
        if '<w:rPr>' in r:
            return r.replace('<w:rPr>', '<w:rPr>' + f, 1).replace('</w:rPr>', '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>', 1)
        return re.sub(r'(<w:r(?:\s[^>]*)?>)', r'\1<w:rPr>%s<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>' % f, r, count=1)
    rest = re.sub(r'<w:r[ >].*?</w:r>', lambda mm: run(mm.group(0)), rest, flags=re.S)
    out = re.sub(r'(<w:sz(?:Cs)? w:val=")\d+"', r'\g<1>28"', open_ + ppr + rest)
    # geplakte webopmaak weg: achtergrondkleur, tekstkleur, links
    out = re.sub(r'<w:shd\s[^>]*/>|<w:color\s[^>]*/>|<w:highlight\s[^>]*/>|<w:rStyle\s[^>]*/>', '', out)
    out = re.sub(r'<w:hyperlink[^>]*>|</w:hyperlink>', '', out)
    return out

def clean_breaks(p):
    p = re.sub(r'<w:pageBreakBefore(?:\s+w:val="[^"]*")?\s*/>', '', p)
    p = re.sub(r'<w:br\s+w:type="page"\s*/>', '', p)
    return p

def make_bold(p):
    def fix(r):
        if '<w:rPr>' in r:
            if not on(re.search(r'<w:rPr>.*?</w:rPr>', r, re.S).group(0), 'b'):
                r = re.sub(r'<w:b(?:\s+w:val="[^"]*")?\s*/>', '', r)
                r = r.replace('<w:rPr>', '<w:rPr><w:b/><w:bCs/>', 1)
            return r
        return re.sub(r'(<w:r(?:\s[^>]*)?>)', r'\1<w:rPr><w:b/><w:bCs/></w:rPr>', r, count=1)
    return re.sub(r'<w:r[ >].*?</w:r>', lambda m: fix(m.group(0)), p, flags=re.S)

def refrein_par(template):
    ppr = re.search(r'<w:pPr>.*?</w:pPr>', template, re.S)
    rpr = re.search(r'<w:r[ >].*?(<w:rPr>.*?</w:rPr>)', template, re.S)
    run = '<w:r>%s<w:t>REFREIN</w:t></w:r>' % (rpr.group(1) if rpr else '<w:rPr></w:rPr>')
    return make_bold('<w:p>%s%s</w:p>' % (ppr.group(0) if ppr else '', run))

def label_kind(p):
    t = ptext(p).strip()
    m = re.fullmatch(r'\[(.*)\]', t)
    if not m:
        return None
    lab = m.group(1).lower()
    if 'pre' in lab or 'post' in lab:
        return 'ander'
    for k in REFREIN_LABELS:
        if k in lab:
            return k
    return 'ander'

def strofen(pars):
    blocks, cur = [], []
    for p in pars:
        if ptext(p).strip():
            cur.append(p)
        elif cur:
            blocks.append(cur); cur = []
    if cur:
        blocks.append(cur)
    return blocks

def zonder_labels(pars):
    """Geen labels: het refrein is de strofe (min. 2 regels) die het vaakst
    letterlijk terugkomt. Eerste keer vet, latere keren REFREIN."""
    stats = {'labels': 0, 'vet': 0, 'ingekort': 0, 'refrein_geraden': 0}
    blocks = strofen(pars)
    keys = ['\n'.join(ptext(p).strip() for p in b) for b in blocks]
    tel = {}
    for b, k in zip(blocks, keys):
        if len(b) >= 2:
            tel[k] = tel.get(k, 0) + 1
    herhaald = [k for k, n in tel.items() if n >= 2]
    if not herhaald:
        return pars, stats
    ref = max(herhaald, key=lambda k: (tel[k], len(k)))
    stats['refrein_geraden'] = 1
    out, gezien = [], False
    for b, k in zip(blocks, keys):
        if out:
            out.append(re.sub(r'<w:r[ >].*?</w:r>', '', b[0], flags=re.S))
        if k == ref:
            if gezien:
                out.append(refrein_par(b[0])); stats['ingekort'] += 1
            else:
                out.extend(make_bold(p) for p in b); stats['vet'] += len(b); gezien = True
        else:
            out.extend(b)
    return out, stats

JUNK_START = re.compile(r'^\s*You might also like\s*$', re.I)
JUNK_LINE = re.compile(r'^\s*(\d+\s+Contributors?.*|.*\bLyrics$|\d*\s*Embed|See .* Live|Get tickets as low as.*)\s*$', re.I)

def strip_junk(pars):
    """Haalt websiterommel weg die mee geplakt wordt (Genius e.d., Geertrui 08/12/2026):
    het blok "You might also like" met de aanbevolen liedjes/artiesten erna (tot de
    volgende [label] of lege regel), en losse regels als "12 Contributors", "Embed".
    Staat "You might also like" achteraan een tekstregel geplakt, dan wordt enkel
    dat stuk weggeknipt."""
    out, skip, n = [], False, 0
    for p in pars:
        t = ptext(p).strip()
        if skip:
            if not t or label_kind(p):
                skip = False
            else:
                n += 1; continue
        if JUNK_START.match(t):
            skip = True; n += 1; continue
        if t and JUNK_LINE.match(t) and not label_kind(p):
            n += 1; continue
        if t.endswith('You might also like') and t != 'You might also like':
            p = re.sub(r'\s*You might also like(</w:t>)', r'\1', p); skip = True; n += 1
        out.append(p)
    return out, n

def process_song(pars):
    """pars: lijst paragraaf-XML (zonder titel). Geeft (nieuwe lijst, stats)."""
    pars = [clean_breaks(p) for p in pars]
    pars, _rommel = strip_junk(pars)
    if not any(label_kind(p) for p in pars):
        al_opgemaakt = any(ptext(p).strip() == 'REFREIN' for p in pars) or any(
            ptext(p).strip() and all(on((re.search(r'<w:rPr>.*?</w:rPr>', r, re.S) or re.match('', '')).group(0), 'b')
                                     for r in re.findall(r'<w:r[ >].*?</w:r>', p, re.S) if ptext(r).strip())
            for p in pars)
        if al_opgemaakt:  # vet/REFREIN staat er al: niets raden, opmaak overnemen
            return pars, {'labels': 0, 'vet': sum(1 for p in pars if '<w:b' in p and ptext(p).strip()), 'ingekort': 0}
        return zonder_labels(pars)
    # blokken: (kind, [paragrafen]) ; lege paragrafen sluiten een blok af
    blocks, cur, kind = [], [], None
    refkind = None
    stats = {'labels': 0, 'vet': 0, 'ingekort': 0}
    def flush():
        nonlocal cur
        if cur:
            blocks.append((kind, cur))
        cur = []
    for p in pars:
        k = label_kind(p)
        if k:
            stats['labels'] += 1
            flush()
            kind = k
            if refkind is None and k in REFREIN_LABELS:
                refkind = k
            continue
        if not ptext(p).strip():
            flush(); kind = None
            continue
        cur.append(p)
    flush()
    out, seen = [], []
    for k, b in blocks:
        if out:
            out.append(re.sub(r'<w:r[ >].*?</w:r>', '', b[0], flags=re.S))  # lege regel
        if k is not None and k == refkind:
            key = '\n'.join(ptext(p).strip() for p in b)
            if key in seen:
                out.append(refrein_par(b[0])); stats['ingekort'] += 1
                continue
            seen.append(key)
            out.extend(make_bold(p) for p in b); stats['vet'] += len(b)
        else:
            out.extend(b)
    return out, stats

def trim(pars):
    while pars and not ptext(pars[0]).strip(): pars.pop(0)
    while pars and not ptext(pars[-1]).strip(): pars.pop()
    res = []
    for p in pars:
        if not ptext(p).strip() and res and not ptext(res[-1]).strip():
            continue
        res.append(p)
    return res

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 2:
        sys.exit(__doc__)
    src, doel = args
    vervang, proef = '--vervang' in sys.argv, '--proef' in sys.argv
    z = zipfile.ZipFile(src)
    x = z.read('word/document.xml').decode('utf-8')
    head, rest = x.split('<w:body>', 1)
    body, tail = rest.rsplit('</w:body>', 1)
    sect = re.search(r'<w:sectPr[ >].*?</w:sectPr>\s*$', body, re.S)
    sectpr = sect.group(0) if sect else ''
    if sect: body = body[:sect.start()]
    pars = [q for p in re.findall(r'<w:p[ >].*?</w:p>|<w:p/>', body, re.S) for q in split_br(p)]
    songs, cur = [], None
    for p in pars:
        if is_title(p):
            cur = [clean_breaks(p), []]; songs.append(cur)
        elif cur is not None:
            cur[1].append(p)
    if not songs:
        sys.exit('Geen titelregels (vet + onderlijnd, "Titel - ARTIEST") gevonden.')
    for title, sp in songs:
        naam = ptext(title).strip().replace('/', ' + ')
        naam = re.sub(r'\s+', ' ', naam)
        sp, st = process_song(sp)
        sp = trim(sp)
        tekst = [ptext(p).strip() for p in sp if ptext(p).strip()]
        if not tekst or tekst == ['(tekst volgt)']:
            print(f'{naam[:50]:50} OVERGESLAGEN (nog geen tekst)'); continue
        pad = os.path.join(doel, naam + '.docx')
        actie = 'nieuw'
        if os.path.exists(pad):
            if not vervang:
                print(f'{naam[:50]:50} OVERGESLAGEN (bestaat al; --vervang om te vervangen)'); continue
            actie = 'vervangen (oude -> _oud)'
        print(f'{naam[:50]:50} regels={len(tekst):3} labels_weg={st["labels"]:2} '
              f'vet={st["vet"]:2} REFREIN={st["ingekort"]}'
              f'{" (refrein geraden)" if st.get("refrein_geraden") else ""}'
              f'{" (GEEN refrein gevonden)" if not st["vet"] else ""} {actie}')
        if proef:
            continue
        if os.path.exists(pad):
            oud = os.path.join(doel, naam + '_oud.docx'); n = 2
            while os.path.exists(oud):
                oud = os.path.join(doel, f'{naam}_oud{n}.docx'); n += 1
            os.rename(pad, oud)
        doc = head + '<w:body>' + huisstijl(title, 120) + ''.join(huisstijl(p) for p in sp) + sectpr + '</w:body>' + tail
        tmp = pad + '.tmp'
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as out:
            for naam_in_zip in z.namelist():
                data = doc.encode('utf-8') if naam_in_zip == 'word/document.xml' else z.read(naam_in_zip)
                out.writestr(naam_in_zip, data)
        os.replace(tmp, pad)

if __name__ == '__main__':
    main()
