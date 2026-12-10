#!/bin/bash
# Build dist/WKS-Staff-Planner-x86_64.AppImage from this source.
# The bundled Python and the AppImage tool are in packaging/toolchain (kept out of git).
set -eu
app=$(cd "$(dirname "$0")/.." && pwd)
tools="$app/packaging/toolchain"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
python3 -B -m unittest discover -s "$app/tests"
cp -a "$tools/School.AppDir" "$stage/AppDir"
rm -rf "$stage/AppDir/planner"
cp -a "$app/planner" "$stage/AppDir/planner"
"$app/packaging/fetch-pypdf.sh" "$stage/AppDir/planner"
find "$stage/AppDir/planner" -name __pycache__ -prune -exec rm -rf {} +
cp "$app/AppRun" "$app/wks-staff-planner.desktop" "$app/wks-staff-planner.png" "$stage/AppDir/"
mkdir -p "$app/dist"
tool="$tools/appimage/squashfs-root/appimagetool-prefix/AppRun"
[ -x "$tool" ] || tool="$tools/appimage/squashfs-root/AppRun"
# Strongest zstd level and 1 MB blocks keep the AppImage small (under 25 MB) without slowing start-up much.
ARCH=x86_64 "$tool" --runtime-file "$tools/appimage/runtime" \
    --mksquashfs-opt -Xcompression-level --mksquashfs-opt 22 --mksquashfs-opt -b --mksquashfs-opt 1M \
    "$stage/AppDir" "$app/dist/WKS-Staff-Planner-x86_64.AppImage" >"$app/dist/build.log" 2>&1
echo "Built $app/dist/WKS-Staff-Planner-x86_64.AppImage"
