#!/bin/zsh
set -eu
cd "${0:A:h}"
source_app="${1:?Specify an existing BojeongStudio Apple Silicon .app with the runtime installed}"
out="$PWD/build/보정스튜디오.app"
[[ ! -e "$out" ]] || { echo "Move the previous build first"; exit 1; }
codesign --verify --strict "$source_app"
res="$out/Contents/Resources"
mkdir -p "$res/core" "$out/Contents/MacOS"
ditto "$source_app/Contents/Resources/runtime" "$res/runtime"
ditto "$source_app/Contents/Resources/core/models" "$res/core/models"
ditto core "$res/core"
cp Info.plist "$out/Contents/"
cp update.pub Gyeol.icns "$res/"
xcrun swiftc -swift-version 5 -target arm64-apple-macos14.0 main.swift -o "$out/Contents/MacOS/BojeongStudio"
codesign --force --sign - "$out"
codesign --verify --strict "$out"
echo "$out"
