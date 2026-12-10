#!/bin/bash
# Make packaging/toolchain for packaging/build.sh where it is not there yet (on GitHub, or a new computer):
# a standalone Python 3.12 in School.AppDir/usr and the AppImage tool and runtime, each pinned by SHA-256.
# An existing toolchain (as on the teacher's computer) is left as it is.
set -eu
app=$(cd "$(dirname "$0")/.." && pwd)
tools="$app/packaging/toolchain"
python_url="https://github.com/astral-sh/python-build-standalone/releases/download/20261208/cpython-3.12.16%2B20261208-x86_64-unknown-linux-gnu-install_only.tar.gz"
python_sha256=806a07aa04d11dc3d630be26c1b17b282a87b306044dd5c21adaea0a43f05998
tool_url="https://github.com/AppImage/appimagetool/releases/download/1.9.0/appimagetool-x86_64.AppImage"
tool_sha256=46fdd785094c7f6e545b61afcfb0f3d98d8eab243f644b4b17698c01d06083d1
runtime_url="https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64"
runtime_sha256=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

fetch() {  # url sha256 destination
    curl -sSfL -o "$3.part" "$1"
    echo "$2  $3.part" | sha256sum -c --quiet
    mv "$3.part" "$3"
}

mkdir -p "$tools/appimage"
if [ ! -x "$tools/School.AppDir/usr/bin/python3.12" ]; then
    work=$(mktemp -d)
    fetch "$python_url" "$python_sha256" "$work/python.tar.gz"
    tar -xzf "$work/python.tar.gz" -C "$work"
    py="$work/python"
    rm -rf "$py/include" "$py/share" "$py/lib/pkgconfig" "$py/bin/idle3"* "$py/bin/pip"* "$py/bin/2to3"* \
        "$py/lib/python3.12/"{test,idlelib,tkinter,turtledemo,ensurepip,lib2to3,site-packages/pip} \
        "$py/lib/python3.12/config-3.12-x86_64-linux-gnu" "$py/lib/"libtcl* "$py/lib/"libtk* "$py/lib/"tcl* "$py/lib/"tk* "$py/lib/"itcl* "$py/lib/"thread* \
        "$py/lib/python3.12/lib-dynload/"{_tkinter,_test,xxlimited,_xxtest,_ctypes_test}*
    # The standalone build keeps its debugging symbols; the planner does not need them.
    find "$py" -type f \( -name '*.so*' -o -path '*/bin/python3*' \) -exec strip --strip-unneeded {} + 2>/dev/null || true
    find "$py" -name __pycache__ -prune -exec rm -rf {} +
    mkdir -p "$tools/School.AppDir"
    rm -rf "$tools/School.AppDir/usr"
    mv "$py" "$tools/School.AppDir/usr"
    rm -rf "$work"
fi
if [ ! -x "$tools/appimage/squashfs-root/AppRun" ] && [ ! -x "$tools/appimage/squashfs-root/appimagetool-prefix/AppRun" ]; then
    fetch "$tool_url" "$tool_sha256" "$tools/appimage/appimagetool.AppImage"
    chmod +x "$tools/appimage/appimagetool.AppImage"
    (cd "$tools/appimage" && ./appimagetool.AppImage --appimage-extract >/dev/null)
fi
[ -f "$tools/appimage/runtime" ] || fetch "$runtime_url" "$runtime_sha256" "$tools/appimage/runtime"
echo "Toolchain ready in $tools"
