#!/usr/bin/env python3
"""Hoofdlettercontrole vóór het maken van een zangboekje (Geertrui, 04/12/2026).

Controleert in payload.json:
  1. elke regel (en elk deel na een tab, de tweede kolom) begint met een hoofdletter;
  2. een losse "i" in Engelse teksten is altijd "I" (ook i'm, i'll, i´ve, i'd ...).

Gebruik:
  python3 scripts/hoofdletter-check.py payload.json            # enkel melden
  python3 scripts/hoofdletter-check.py payload.json --preview voorbeeld.json
        # kopie van de payload waarin elke afwijking ⟦fluo⟧ gemarkeerd is: maak
        # daarmee een voorbeeld-PDF (generate.js) en toon die aan Geertrui
  python3 scripts/hoofdletter-check.py payload.json --fix      # aanpassen (pas na "ja" van Geertrui)

Het script toont per liedje enkel aantallen en regelnummers met de eerste twee
woorden, nooit volledige liedteksten.
"""
import sys, json, re

OPMAAK = r'(?:\*{1,3}|_{1,2}|[\s"\'“‘(\[¡¿-])*'
LOSSE_I = re.compile(r"(?<![\w'’´])i(?=(?:['’´](?:m|ll|ve|d|s)\b)|(?![\w'’´]))")
NL_HINT = re.compile(r"\b(ik|je|het|een|niet|zijn|wij|jij|van|maar)\b", re.I)

def eerste_letter(deel):
    m = re.match(OPMAAK, deel)
    k = m.end()
    return k if k < len(deel) else None

def check_regel(regel, engels, fluo=False):
    """Geeft (fouten, verbeterde regel). Met fluo=True: de regel met elke
    afwijking tussen ⟦ ⟧ (ongewijzigd), voor het voorbeeld."""
    fouten = []
    delen = re.split(r'(\t+)', regel)
    for j in range(0, len(delen), 2):
        d = delen[j]
        k = eerste_letter(d)
        if k is not None and d[k].isalpha() and d[k].islower():
            fouten.append('kleine letter' + (' (2e kolom)' if j else ''))
            m = re.match(r'\w+', d[k:])
            if fluo:
                # markeer het hele eerste woord; een losse i wordt hieronder gemarkeerd
                if not (engels and LOSSE_I.match(d, k)):
                    delen[j] = d[:k] + '⟦' + m.group(0) + '⟧' + d[k + len(m.group(0)):]
            else:
                delen[j] = d[:k] + d[k].upper() + d[k + 1:]
    nieuw = ''.join(delen)
    if engels:
        n = len(LOSSE_I.findall(nieuw))
        if n:
            fouten.append(f'{n}× losse i')
            nieuw = LOSSE_I.sub('⟦i⟧' if fluo else 'I', nieuw)
    return fouten, nieuw

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pad, fix = sys.argv[1], '--fix' in sys.argv
    voorbeeld = sys.argv[sys.argv.index('--preview') + 1] if '--preview' in sys.argv else None
    data = json.load(open(pad, encoding='utf-8'))
    totaal = 0
    for s in data['songs']:
        regels = s.get('lyrics', '').split('\n')
        engels = len(NL_HINT.findall(s.get('lyrics', ''))) < 5
        meld, uit = [], []
        for nr, r in enumerate(regels, 1):
            f, n = check_regel(r, engels)
            if voorbeeld:
                n = check_regel(r, engels, fluo=True)[1]
            if f:
                woorden = ' '.join(re.sub(r'[*_]', '', r).split()[:2])
                meld.append(f'    regel {nr} ("{woorden} …"): {", ".join(f)}')
            uit.append(n)
        if meld:
            totaal += len(meld)
            print(f'{s["naam"]}: {len(meld)} regel(s)' + ('' if engels else ' [geen Engelse tekst: i niet gecontroleerd]'))
            print('\n'.join(meld[:8]) + (f'\n    … en nog {len(meld) - 8}' if len(meld) > 8 else ''))
        if fix or voorbeeld:
            s['lyrics'] = '\n'.join(uit)
    if voorbeeld:
        json.dump(data, open(voorbeeld, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'VOORBEELD: {totaal} regel(s) fluo gemarkeerd in {voorbeeld}')
    elif fix:
        json.dump(data, open(pad, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'AANGEPAST: {totaal} regel(s) in {pad}')
    else:
        print(f'TOTAAL: {totaal} regel(s) met een afwijking' if totaal else 'OK: geen afwijkingen')

if __name__ == '__main__':
    main()
