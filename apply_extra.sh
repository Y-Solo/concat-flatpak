#!/bin/sh
# Runs once at install/update time inside the Flatpak sandbox (offline, only
# the runtime /usr and /app/extra are bound). Unpacks the official Concat .deb
# into /app/extra/concat and removes the archive.
set -eu

extra_root="${EXTRA_ROOT:-/app/extra}"
archive="concat.deb"

cd "$extra_root"
[ -f "$archive" ] || { echo "missing extra-data: $archive" >&2; exit 1; }

rm -rf concat work
mkdir -p concat work

# A .deb is an ar archive: debian-binary, control.tar.*, data.tar.*.
bsdtar -xf "$archive" -C work
found=0
for f in work/data.tar.*; do
    [ -f "$f" ] || continue
    bsdtar --no-same-owner -xf "$f" -C concat
    found=1
done
[ "$found" = 1 ] || { echo "data.tar.* missing from concat.deb" >&2; exit 1; }

[ -x concat/opt/concat/concat ] || { echo "concat binary missing after unpack" >&2; exit 1; }
[ -d concat/opt/concat/lib ] || { echo "concat bundled libs missing after unpack" >&2; exit 1; }

rm -rf work concat.deb
