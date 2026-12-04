#!/usr/bin/env python3
"""Hoofdlettercorrectie in een apart liedjesbestand (.docx), na "ja" van Geertrui.

Zelfde regels als scripts/hoofdletter-check.py: hoofdletter aan het begin van
elke regel (ook na een tab of zacht regeleinde) en losse "i" → "I" in Engelse
teksten. De opmaak blijft ongewijzigd; enkel letters in <w:t> veranderen.

Gebruik: python3 scripts/hoofdletter-docx.py in.docx uit.docx
Drukt enkel het aantal aanpassingen af.
"""
import sys, re, zipfile, html, importlib.util, os

spec = importlib.util.spec_from_file_location('hc', os.path.join(os.path.dirname(__file__), 'hoofdletter-check.py'))
hc = importlib.util.module_from_spec(spec); spec.loader.exec_module(hc)

def fix_xml(x):
    tekst = ' '.join(html.unescape(t) for t in re.findall(r'<w:t[^>]*>([^<]*)</w:t>', x))
    engels = len(hc.NL_HINT.findall(tekst)) < 5
    teller = [0]

    def fix_p(m):
        p = m.group(0)
        start = [True]   # staan we aan het begin van een regel/kolom?
        def tok(mm):
            t = mm.group(0)
            if t.startswith('<w:tab') or t.startswith('<w:br'):
                start[0] = True
                return t
            open_, inhoud, sluit = mm.group(1), mm.group(2), mm.group(3)
            s = html.unescape(inhoud)
            nieuw = s
            if start[0]:
                k = re.match(r'[\s"\'“‘(\[¡¿*_-]*', s).end()
                if k < len(s):
                    if s[k].isalpha() and s[k].islower():
                        nieuw = s[:k] + s[k].upper() + s[k + 1:]
                    start[0] = False
            if engels:
                nieuw = hc.LOSSE_I.sub('I', nieuw)
            if nieuw != s:
                teller[0] += 1
                return open_ + html.escape(nieuw, quote=False) + sluit
            return t
        return re.sub(r'(<w:t(?:\s[^>]*)?>)([^<]*)(</w:t>)|<w:tab/>|<w:br[^>]*/>', tok, p)

    x = re.sub(r'<w:p[ >].*?</w:p>', fix_p, x, flags=re.S)
    return x, teller[0]

def main():
    src, dst = sys.argv[1], sys.argv[2]
    zin = zipfile.ZipFile(src)
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == 'word/document.xml':
                x, n = fix_xml(data.decode('utf-8'))
                data = x.encode('utf-8')
                print(f'{os.path.basename(src)}: {n} tekststuk(ken) aangepast')
            zout.writestr(item, data)

if __name__ == '__main__':
    main()
