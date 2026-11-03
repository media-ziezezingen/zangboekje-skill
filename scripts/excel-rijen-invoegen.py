# Gebruik: python3 scripts/excel-rijen-invoegen.py <uitgepakte-xlsx-map> <plan.json>
# plan.json = [[rij_waarvoor_invoegen, "Titel", "Artiest"], ...] (rijnummers van het origineel)
import re, sys, html, json
d, planf = sys.argv[1], sys.argv[2]
plan = json.load(open(planf))
sp = d + '/xl/sharedStrings.xml'; wp = d + '/xl/worksheets/sheet1.xml'
ss = open(sp, encoding='utf-8').read(); x = open(wp, encoding='utf-8').read()
def add_ss(t):
    global ss
    idx = len(re.findall(r'<si>', ss))
    ss = ss.replace('</sst>', '<si><t xml:space="preserve">%s</t></si></sst>' % html.escape(t, quote=False))
    return idx
inserts = {}
for pos, t, a in plan: inserts.setdefault(pos, []).append((add_ss(t), add_ss(a)))
cnt = len(re.findall(r'<si>', ss))
ss = re.sub(r'uniqueCount="\d+"', 'uniqueCount="%d"' % cnt, ss, count=1)
m = re.search(r' count="(\d+)"', ss)
if m: ss = ss.replace(m.group(0), ' count="%d"' % (int(m.group(1)) + 2 * len(plan)), 1)
head, rest = x.split('<sheetData>', 1); body, tail = rest.split('</sheetData>', 1)
rows = re.findall(r'<row [^>]*?(?:/>|>.*?</row>)', body, re.S)
assert ''.join(rows) == body
def renum(row, new):
    row = re.sub(r'^<row r="\d+"', '<row r="%d"' % new, row)
    return re.sub(r'(<c r="[A-Z]+)\d+"', lambda mm: '%s%d"' % (mm.group(1), new), row)
def setcell(row, col, r, idx):
    return re.sub(r'(<c r="%s%d"[^>/]*?)(?: t="\w+")?(?:/>|>.*?</c>)' % (col, r),
                  lambda mm: '%s t="s"><v>%d</v></c>' % (re.sub(r' t="\w+"', '', mm.group(1)), idx), row)
out = []; shift = 0
for row in rows:
    r = int(re.match(r'<row r="(\d+)"', row).group(1))
    for ti, ai in inserts.get(r, []):
        newr = r + shift
        tmpl = renum(row, newr)  # template = row being pushed down (same styling band)
        tmpl = re.sub(r'(<c r="([A-Z])%d"[^>/]*)(?: t="\w+")?>.*?</c>' % newr, lambda mm: re.sub(r' t="\w+"', '', mm.group(1)) + '/>', tmpl)  # clear all values
        tmpl = setcell(tmpl, 'F', newr, ti); tmpl = setcell(tmpl, 'G', newr, ai)
        out.append(tmpl); shift += 1
    out.append(renum(row, r + shift))
dropped = out[len(out) - shift:]
assert all('<v>' not in z for z in dropped), 'trailing rows not empty'
out = out[:len(out) - shift]
x = head + '<sheetData>' + ''.join(out) + '</sheetData>' + tail
open(sp, 'w', encoding='utf-8').write(ss); open(wp, 'w', encoding='utf-8').write(x)
print('ok', cnt, len(out), shift)
