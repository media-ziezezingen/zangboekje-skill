#!/bin/bash
# Genereer docx + PDF en controleer dat de Anton-letter in de PDF zit.
# De docx-bibliotheek kiest bij elk genereren een willekeurige sleutel voor het
# ingesloten Anton-lettertype; bij sommige sleutels laat LibreOffice Anton weg
# (titel valt dan terug op een andere letter). Dan gewoon opnieuw genereren.
# Gebruik: scripts/genereer-en-pdf.sh payload.json uit.docx   (PDF komt ernaast)
set -e
P="$1"; D="$2"; DIR="$(cd "$(dirname "$D")" && pwd)"; PDF="$DIR/$(basename "${D%.docx}").pdf"
for k in 1 2 3 4 5 6; do
  node "$(dirname "$0")/../generate.js" "$P" "$D"
  rm -f "$PDF"; soffice --headless --convert-to pdf --outdir "$DIR" "$D" >/dev/null 2>&1
  if pdffonts "$PDF" 2>/dev/null | grep -q Anton; then echo "PDF OK (Anton aanwezig): $PDF"; exit 0; fi
  echo "Anton ontbreekt in de PDF, opnieuw genereren ($k)"
done
echo "FOUT: Anton blijft ontbreken"; exit 1
