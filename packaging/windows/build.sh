#!/bin/bash
# Build dist/WKS-Staff-Planner-Windows.zip: a folder staff unzip and open with "WKS Staff Planner.exe".
# Needs: MinGW-w64 (x86_64-w64-mingw32-gcc, windres), zip, and internet the first time
# (the Windows Python is downloaded once into packaging/toolchain/windows, which is kept out of git).
set -eu
app=$(cd "$(dirname "$0")/../.." && pwd)
here="$app/packaging/windows"
tools="$app/packaging/toolchain/windows"
python_version=3.13.17
python_zip="python-$python_version-embed-amd64.zip"
python_sha256=9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38
name="WKS Staff Planner"

python3 -B -m unittest discover -s "$app/tests"

mkdir -p "$tools"
if [ ! -f "$tools/$python_zip" ]; then
    curl -sSfL -o "$tools/$python_zip.part" "https://www.python.org/ftp/python/$python_version/$python_zip"
    mv "$tools/$python_zip.part" "$tools/$python_zip"
fi
echo "$python_sha256  $tools/$python_zip" | sha256sum -c --quiet

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
out="$stage/$name"
mkdir -p "$out/python"

x86_64-w64-mingw32-windres -I "$here" "$here/launcher.rc" -O coff -o "$stage/launcher.res"
x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows -Wall -o "$out/$name.exe" "$here/launcher.c" "$stage/launcher.res" \
    -lole32 -luuid -lshell32 -lcomctl32 -ladvapi32

unzip -q "$tools/$python_zip" -d "$out/python"
# The bundled Python finds the planner's own modules next to it, and nothing from the computer.
printf 'python%s.zip\n.\n..\\planner\n' "$(echo "$python_version" | cut -d. -f1,2 | tr -d .)" > "$out/python/python$(echo "$python_version" | cut -d. -f1,2 | tr -d .)._pth"

cp -a "$app/planner" "$out/planner"
"$app/packaging/fetch-pypdf.sh" "$out/planner"
find "$out/planner" -name __pycache__ -prune -exec rm -rf {} +

mkdir -p "$app/dist"
rm -f "$app/dist/WKS-Staff-Planner-Windows.zip"
(cd "$stage" && zip -q -r -9 "$app/dist/WKS-Staff-Planner-Windows.zip" "$name")
echo "Built $app/dist/WKS-Staff-Planner-Windows.zip"
