#!/bin/bash
# Populate _native/ with Fortran source files from ../../src/
# Applies gfortran compatibility fixes for VAX/DEC extensions.
# Author: Xiangning Chu (chuxiangning_at_gmail.com)
#
# WARNING: DO NOT RUN THIS TO "REFRESH" THE SOURCES.
#
# This script made the first version of gcpm/, xform/ and iri-2020/ from the
# original distributions in src/, which is not part of the repository. It was
# written for the IRI-2020 distribution. The directory iri-2020/ has since been
# replaced by iri-2026/, which was made by hand from the iri2026 package (see
# iri-2026/README.md) and not by this script; the directory names and the list
# of IRI files below were changed to match it. The tracked files have been
# edited since, and the script has no step that reproduces those edits. Running
# it overwrites the tracked files and undoes:
#   - the corrections to the GCPM sources in gcpm/ (see CHANGELOG.md: results
#     that depended on the order of evaluation, the NeQuick topside option in
#     iri_sm.for, the plasmapause search, the field-aligned bridge);
#   - the edits to the IRI sources in iri-2026/ (see iri-2026/README.md);
#   - the IRI index files apf107.dat and ig_rz.dat in iri-2026/, which are
#     newer than those of the IRI-2020 distribution.
# It is kept as a record of where the first version of the files came from and
# of the automatic changes made to them. To run it anyway, pass
# --overwrite-tracked-sources and compare the result with git afterwards
# (git diff).

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC="$SCRIPT_DIR/../../src"

GCPM_FILES="gcpm_v24.for ne_inner_ps_trough.for iri_ps_bridge.for
            iri_ps_eq_bridge.for ne_iri_ps_trough.for ne_iri_ps_trough_eq.for
            ne_iri_cap.for bulge.for iri_sm.for pp_profile.for switchon.for"
IRI_FILES="irisub.for irifun.for igrf.for cira.for iridreg.for iritec.for
           iriflip.for rocdrift.for"

if [ "$1" != "--overwrite-tracked-sources" ]; then
    echo "populate.sh: not run." >&2
    echo "It overwrites the tracked sources in $SCRIPT_DIR with the original" >&2
    echo "distributions from $SRC and so undoes every correction made to them since" >&2
    echo "(see the warning at the top of this script)." >&2
    echo "To run it anyway: $0 --overwrite-tracked-sources" >&2
    exit 1
fi

# Everything is checked before anything is written: a missing input must not
# leave empty or half-copied files behind.
if [ ! -d "$SRC" ]; then
    echo "populate.sh: the source directory $SRC does not exist." >&2
    echo "It holds the original distributions (gcpm_v24/, xform/, iri-2026/) and is" >&2
    echo "not part of the repository. Nothing was changed." >&2
    exit 1
fi
missing=0
for d in gcpm_v24 xform iri-2026; do
    if [ ! -d "$SRC/$d" ]; then
        echo "populate.sh: missing directory $SRC/$d" >&2
        missing=1
    fi
done
for f in $GCPM_FILES; do
    if [ ! -f "$SRC/gcpm_v24/$f" ]; then
        echo "populate.sh: missing file $SRC/gcpm_v24/$f" >&2
        missing=1
    fi
done
for f in $IRI_FILES; do
    if [ ! -f "$SRC/iri-2026/$f" ]; then
        echo "populate.sh: missing file $SRC/iri-2026/$f" >&2
        missing=1
    fi
done
for pattern in "xform/*.FOR" "xform/*.for" "iri-2026/*.dat" "iri-2026/*.asc"; do
    if ! ls "$SRC"/$pattern >/dev/null 2>&1; then
        echo "populate.sh: no files match $SRC/$pattern" >&2
        missing=1
    fi
done
if [ "$missing" -ne 0 ]; then
    echo "populate.sh: $SRC is incomplete. Nothing was changed." >&2
    exit 1
fi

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
for f in $GCPM_FILES; do
    fix_source "$SRC/gcpm_v24/$f" "$SCRIPT_DIR/gcpm/$f"
done

# --- xform coordinate transform library ---
echo "[2/3] Copying xform sources..."
for f in "$SRC/xform/"*.FOR "$SRC/xform/"*.for; do
    [ -f "$f" ] && cp "$f" "$SCRIPT_DIR/xform/$(basename "$f")"
done

# --- IRI sources and data files (IRI-2020 when this script was used) ---
echo "[3/3] Copying IRI sources and data files..."
for f in $IRI_FILES; do
    fix_source "$SRC/iri-2026/$f" "$SCRIPT_DIR/iri-2026/$f"
done
# Copy IRI data files
cp "$SRC/iri-2026/"*.dat "$SCRIPT_DIR/iri-2026/"
cp "$SRC/iri-2026/"*.asc "$SCRIPT_DIR/iri-2026/"

echo "=== Done. Compare with the tracked files: git diff ==="
