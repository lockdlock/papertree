#!/bin/bash
# PaperTree-Daten sichern – ohne Docker (z. B. Proxmox-LXC mit systemd-Dienst).
#
# Gegenstück zu papertree-sichern.sh für Installationen, in denen PaperTree
# direkt auf dem Rechner läuft. Wie dort: keine blosse Dateikopie, sondern
# die Online-Backup-Schnittstelle von SQLite, damit die Kopie auch während
# eines Schreibvorgangs stimmig ist.
#
# Aufruf:   papertree-sichern-nativ.sh [ZIELORDNER]
# Umgebung: PAPERTREE_DB          Datenbank (Vorgabe /opt/papertree_data/papertree.sqlite3)
#           PAPERTREE_LOGO_DIR    Logos (Vorgabe: Ordner "logos" neben der Datenbank)
#           PAPERTREE_BACKUP_TAGE wie lange Archive bleiben (Vorgabe 30)
set -euo pipefail

DB="${PAPERTREE_DB:-/opt/papertree_data/papertree.sqlite3}"
LOGOS="${PAPERTREE_LOGO_DIR:-$(dirname "$DB")/logos}"
ZIEL="${1:-/var/backups/papertree}"
BEHALTEN_TAGE="${PAPERTREE_BACKUP_TAGE:-30}"
STAMP="$(date +%Y-%m-%d_%H%M)"

if [[ ! -f "$DB" ]]; then
    echo "Datenbank $DB nicht gefunden – nichts zu sichern." >&2
    exit 1
fi

mkdir -p "$ZIEL"
ARBEIT="$(mktemp -d)"
trap 'rm -rf "$ARBEIT"' EXIT

echo "[$(date -Is)] PaperTree: stimmige Kopie der Datenbank"
python3 - "$DB" "$ARBEIT/papertree.sqlite3" <<'PYTHON'
import sqlite3
import sys

quelle = sqlite3.connect(sys.argv[1])
ziel = sqlite3.connect(sys.argv[2])
with ziel:
    quelle.backup(ziel)
ziel.close()
quelle.close()

# Gegenlesen: eine Sicherung, die sich nicht öffnen lässt, ist keine.
pruef = sqlite3.connect(sys.argv[2])
ordner = pruef.execute("SELECT COUNT(*) FROM ordner").fetchone()[0]
geteilt = pruef.execute("SELECT COUNT(*) FROM ordner WHERE benutzer = 0").fetchone()[0]
stand = pruef.execute("SELECT stand FROM schema_stand").fetchone()[0]
pruef.close()
print("   Ordner %d (davon gemeinsam %d), Schemastand %d" % (ordner, geteilt, stand))
PYTHON

if [[ -d "$LOGOS" ]]; then
    cp -a "$LOGOS" "$ARBEIT/logos"
fi

ARCHIV="$ZIEL/papertree-$STAMP.tar.gz"
tar -czf "$ARCHIV" -C "$ARBEIT" .
chmod 600 "$ARCHIV"
echo "[$(date -Is)] PaperTree: $ARCHIV"

# Alte Archive entfernen.
find "$ZIEL" -maxdepth 1 -name 'papertree-*.tar.gz' -mtime +"$BEHALTEN_TAGE" -delete
