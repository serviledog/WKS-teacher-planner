#!/bin/bash
set -eu
ARCH=x86_64 work/appimage/squashfs-root/appimagetool-prefix/AppRun --runtime-file work/appimage/runtime work/wks-release/School.AppDir outputs/WKS-School-Planner/WKS-Staff-Planner-x86_64.AppImage >work/wks-release/build.log 2>&1
