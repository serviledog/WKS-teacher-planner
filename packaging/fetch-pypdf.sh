#!/bin/bash
# Put pypdf (reads text from PDFs for the file converter) into <planner folder>/vendor of a build.
# Usage: packaging/fetch-pypdf.sh <planner folder in the build>
# The wheel is downloaded once into packaging/toolchain (kept out of git) and checked against its pinned SHA-256.
set -eu
app=$(cd "$(dirname "$0")/.." && pwd)
version=7.3.1
wheel="pypdf-$version-py3-none-any.whl"
sha256=2068a8b29c28e498eb1c1fe531c53ef8f9be323252cb42fb9b3d1d3190ea91c3
tools="$app/packaging/toolchain"
mkdir -p "$tools"
if [ ! -f "$tools/$wheel" ]; then
    curl -sSfL -o "$tools/$wheel.part" "https://files.pythonhosted.org/packages/py3/p/pypdf/$wheel"
    mv "$tools/$wheel.part" "$tools/$wheel"
fi
echo "$sha256  $tools/$wheel" | sha256sum -c --quiet
rm -rf "$1/vendor"
mkdir -p "$1/vendor"
python3 -m zipfile -e "$tools/$wheel" "$1/vendor"
