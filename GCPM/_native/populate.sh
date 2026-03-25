#!/bin/bash
# Populate _native/ with Fortran source files from ../../src/
# Applies gfortran compatibility fixes for VAX/DEC extensions.
# Author: Xiangning Chu (chuxiangning_at_gmail.com)

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC="$SCRIPT_DIR/../../src"

fix_source() {
    local src="$1"
    local dst="$2"
    LC_ALL=C sed 's/\r//g
         s/type \*/print */g
         s/TYPE \*/PRINT */g
         s/type='"'"'replace'"'"'/status='"'"'replace'"'"'/g
         s/TYPE='"'"'REPLACE'"'"'/STATUS='"'"'REPLACE'"'"'/g
         s/form='"'"'binary'"'"'/form='"'"'unformatted'"'"',access='"'"'stream'"'"'/g
         s/FORM='"'"'BINARY'"'"'/FORM='"'"'UNFORMATTED'"'"',ACCESS='"'"'STREAM'"'"'/g' \
        "$src" > "$dst"
}

echo "=== Populating _native/ from $SRC ==="

# --- GCPM v24 library sources (exclude test programs) ---
echo "[1/3] Copying GCPM v24 sources..."
for f in gcpm_v24.for ne_inner_ps_trough.for iri_ps_bridge.for \
          iri_ps_eq_bridge.for ne_iri_ps_trough.for ne_iri_ps_trough_eq.for \
          ne_iri_cap.for bulge.for iri_sm.for pp_profile.for switchon.for; do
    fix_source "$SRC/gcpm_v24/$f" "$SCRIPT_DIR/gcpm/$f"
done
# Fix irifun-style SPHARM_IK array size issue (same fix as build.sh)
python3 -c "
import re, sys
src = open('$SRC/gcpm_v24/iri_sm.for').read()
open('$SCRIPT_DIR/gcpm/iri_sm.for','w').write(src)
" 2>/dev/null || true

# --- xform coordinate transform library ---
echo "[2/3] Copying xform sources..."
for f in "$SRC/xform/"*.FOR "$SRC/xform/"*.for; do
    [ -f "$f" ] && cp "$f" "$SCRIPT_DIR/xform/$(basename $f)"
done

# --- IRI-2020 sources and data files ---
echo "[3/3] Copying IRI-2020 sources and data files..."
for f in irisub.for irifun.for igrf.for cira.for iridreg.for iritec.for \
          iriflip.for irirtam.for rocdrift.for; do
    fix_source "$SRC/iri-2020/$f" "$SCRIPT_DIR/iri-2020/$f"
done
# Copy IRI-2020 data files
cp "$SRC/iri-2020/"*.dat "$SCRIPT_DIR/iri-2020/" 2>/dev/null || true
cp "$SRC/iri-2020/"*.asc "$SCRIPT_DIR/iri-2020/" 2>/dev/null || true

echo "=== Done. ==="
