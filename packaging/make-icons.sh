#!/bin/sh
# Rebuild the app icon pictures from planner/web/app-icon.svg (needs Google Chrome and ImageMagick).
# Writes planner/web/app-icon.png, wks-staff-planner.png (AppImage and menu icon) and packaging/windows/planner.ico.
set -eu
app=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
printf '<html><body style="margin:0"><img src="file://%s" width="512" height="512"></body></html>' "$app/planner/web/app-icon.svg" > "$work/icon.html"
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --default-background-color=00000000 \
  --window-size=512,512 --screenshot="$work/512.png" "file://$work/icon.html" >/dev/null 2>&1
for size in 16 24 32 48 64 128 256; do convert "$work/512.png" -filter Lanczos -resize ${size}x${size} "PNG32:$work/$size.png"; done
cp "$work/256.png" "$app/planner/web/app-icon.png"
cp "$work/256.png" "$app/wks-staff-planner.png"
convert "$work/16.png" "$work/24.png" "$work/32.png" "$work/48.png" "$work/64.png" "$work/128.png" "$work/256.png" "$app/packaging/windows/planner.ico"
echo "Icons written."
