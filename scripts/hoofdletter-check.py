#!/usr/bin/env python3
"""Hoofdlettercontrole vóór het maken van een zangboekje (Geertrui, 04/12/2026).

Controleert in payload.json:
  1. elke regel (en elk deel na een tab, de tweede kolom) begint met een hoofdletter;
  2. een losse "i" in Engelse teksten is altijd "I" (ook i'm, i'll, i´ve, i'd ...).

Gebruik:
  python3 scripts/hoofdletter-check.py payload.json            # enkel melden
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

def check_regel(regel, engels):
    fouten, nieuw = [], regel
    delen = re.split(r'(\t+)', nieuw)
    for j in range(0, len(delen), 2):
        d = delen[j]
        k = eerste_letter(d)
        if k is not None and d[k].isalpha() and d[k].islower():
            fouten.append('kleine letter' + (' (2e kolom)' if j else ''))
            delen[j] = d[:k] + d[k].upper() + d[k + 1:]
    nieuw = ''.join(delen)
    if engels:
        n = len(LOSSE_I.findall(nieuw))
        if n:
            fouten.append(f'{n}× losse i')
            nieuw = LOSSE_I.sub('I', nieuw)
    return fouten, nieuw

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pad, fix = sys.argv[1], '--fix' in sys.argv
    data = json.load(open(pad, encoding='utf-8'))
    totaal = 0
    for s in data['songs']:
        regels = s.get('lyrics', '').split('\n')
        engels = len(NL_HINT.findall(s.get('lyrics', ''))) < 5
        meld, uit = [], []
        for nr, r in enumerate(regels, 1):
            f, n = check_regel(r, engels)
            if f:
                woorden = ' '.join(re.sub(r'[*_]', '', r).split()[:2])
                meld.append(f'    regel {nr} ("{woorden} …"): {", ".join(f)}')
            uit.append(n)
        if meld:
            totaal += len(meld)
            print(f'{s["naam"]}: {len(meld)} regel(s)' + ('' if engels else ' [geen Engelse tekst: i niet gecontroleerd]'))
            print('\n'.join(meld[:8]) + (f'\n    … en nog {len(meld) - 8}' if len(meld) > 8 else ''))
        if fix:
            s['lyrics'] = '\n'.join(uit)
    if fix:
        json.dump(data, open(pad, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'AANGEPAST: {totaal} regel(s) in {pad}')
    else:
        print(f'TOTAAL: {totaal} regel(s) met een afwijking' if totaal else 'OK: geen afwijkingen')

if __name__ == '__main__':
    main()
