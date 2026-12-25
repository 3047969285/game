#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root="${1:-"$PWD/out/mac"}"
mkdir -p "$root"
stage=$(mktemp -d "${TMPDIR:-/tmp}/AimForge.XXXXXX")
app="$stage/AimForge.app"
bin="$app/Contents/MacOS"
mkdir -p "$bin" "$app/Contents/Resources"
dotnet publish AimForge.App/AimForge.App.csproj -c Release -r osx-arm64 --self-contained true \
  -m:1 -p:DebugType=None -p:UseSharedCompilation=false -p:NuGetAudit=false \
  "-p:PathMap=$PWD=/_/AimForge" -o "$bin" "${@:2}"
clang -arch arm64 -mmacosx-version-min=13.0 -fobjc-arc -dynamiclib -framework AppKit -framework AVFoundation \
  -install_name @rpath/libAimMac.dylib AimForge.App/Mac/Bridge.m -o "$bin/libAimMac.dylib"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>AimForge.App</string>
<key>CFBundleDisplayName</key><string>AimForge</string>
<key>CFBundleName</key><string>AimForge</string>
<key>CFBundleIdentifier</key><string>io.github.3047969285.aimforge</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
cp README.md "$app/Contents/Resources/"
runtime=$(dotnet --list-runtimes | awk '/^Microsoft.NETCore.App 9[.]/ { version=$2 } END { print version }')
for notice in LICENSE.TXT THIRD-PARTY-NOTICES.TXT; do
  cp "${NUGET_PACKAGES:-$HOME/.nuget/packages}/microsoft.netcore.app.runtime.osx-arm64/$runtime/$notice" "$app/Contents/Resources/"
done
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
ditto -c -k --keepParent "$app" "$root/AimForge-Mac-arm64.zip"
echo "$app"
