#!/usr/bin/env python3
"""Bouw een payload.json voor generate.js uit lokale .docx-liedteksten.

Gebruik:
  python3 scripts/docx-naar-payload.py <uit.json> "<locatie>" <JJJJ-MM-DD> "<naam>=<pad.docx>" ...

- <naam>: de liedjesnaam zoals in het boekje ("Titel - ARTIEST").
- <pad.docx>: het .docx-bestand (bv. in APARTE LIEDJESTEKSTEN in de Drive-map op de Mac).
Vette tekst wordt **vet**, cursief *cursief*, een tab blijft een tab, de titelregel bovenaan valt weg. Het script drukt
alleen tellingen af, nooit de liedtekst zelf.
"""
import sys, re, json, zipfile, html

def isbold(rpr):
    m = re.search(r'<w:b(?:\s+w:val="([^"]*)")?\s*/>', rpr or '')
    return bool(m) and (m.group(1) in (None, '1', 'true', 'on'))

def isflag(rpr, tag):
    m = re.search(r'<w:' + tag + r'(?:\s+w:val="([^"]*)")?\s*/>', rpr or '')
    return bool(m) and (m.group(1) in (None, '1', 'true', 'on'))

def conv(path):
    x = zipfile.ZipFile(path).read('word/document.xml').decode('utf-8')
    body = x.split('<w:body>')[1]
    lines = []
    for p in re.findall(r'<w:p[ >].*?</w:p>|<w:p/>', body, re.S):
        segs = [[]]
        # Witruimte boven de alinea (bv. Google Docs-export) = nieuwe strofe:
        # zet er een lege regel voor (Geertrui, 04/12/2026).
        sp = re.search(r'<w:spacing[^>]*w:before="([0-9.]+)"', p)
        if sp and float(sp.group(1)) >= 200 and lines and lines[-1].strip():
            lines.append('')
        for r in re.findall(r'<w:r[ >].*?</w:r>', p, re.S):
            m = re.search(r'<w:rPr>.*?</w:rPr>', r, re.S)
            b = (isbold(m.group(0) if m else ''), isflag(m.group(0) if m else '', 'i'))  # (vet, cursief)
            for tok in re.findall(r'<w:t[^>]*>[^<]*</w:t>|<w:t/>|<w:tab/>|<w:br[^>]*/>', r):
                if tok.startswith('<w:br'):
                    segs.append([])
                elif tok == '<w:tab/>':
                    segs[-1].append(('\t', b))  # tab blijft tab: kolommen (bv. backing vocals) uitlijnen
                elif tok != '<w:t/>':
                    segs[-1].append((html.unescape(re.sub(r'<[^>]+>', '', tok)), b))
        for s in segs:
            if not ''.join(t for t, _ in s).strip(' \t'):
                lines.append('')
                continue
            groups, cur, cb = [], '', None
            for t, b in s:
                if cb is None or b == cb or not t.strip():
                    cur += t
                    if cb is None or t.strip():
                        cb = b if cb is None else cb
                else:
                    groups.append((cur, cb)); cur, cb = t, b
            groups.append((cur, cb))
            out = ''
            for t, b in groups:
                mk = ('**' if b and b[0] else '') + ('*' if b and b[1] else '')
                if mk and t.strip():
                    lead = t[:len(t) - len(t.lstrip())]; trail = t[len(t.rstrip()):]
                    out += lead + mk + t.strip() + mk + trail
                else:
                    out += t
            lines.append(out.rstrip())
    while lines and not lines[0].strip(): lines.pop(0)
    removed = False
    if lines and ' - ' in lines[0] and lines[0].strip().startswith('**'):
        lines.pop(0); removed = True
    while lines and not lines[0].strip(): lines.pop(0)
    while lines and not lines[-1].strip(): lines.pop()
    res = []
    for l in lines:
        if not l.strip() and res and not res[-1].strip():
            continue
        res.append(l)
    return '\n'.join(res), removed

if __name__ == '__main__':
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    uit, locatie, datum = sys.argv[1:4]
    songs = []
    for arg in sys.argv[4:]:
        naam, pad = arg.split('=', 1)
        txt, removed = conv(pad)
        songs.append({'naam': naam, 'lyrics': txt})
        nl = txt.split('\n')
        print(f"{naam[:45]:45} regels={len(nl):3} vet={sum('**' in l for l in nl):2} titel_weg={removed}")
    json.dump({'locatie': locatie, 'datum': datum, 'songs': songs},
              open(uit, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('OK:', uit)
