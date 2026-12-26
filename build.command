#!/bin/zsh -f
set -eu
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
fail() { print -u2 -- "$1"; exit 1; }
[[ "$(/usr/bin/uname -m)" == arm64 ]] || fail "Apple Silicon Mac의 기본 터미널에서 실행해 주세요."
(( $(sw_vers -productVersion | cut -d. -f1) >= 14 )) || fail "macOS 14 이상이 필요합니다."
xcode-select -p >/dev/null 2>&1 && xcrun --find swiftc >/dev/null 2>&1 || fail "터미널에서 xcode-select --install 을 실행하고 설치를 마친 뒤 다시 시도하세요."
cd "${0:A:h}"
if (( $# == 0 )); then
  target="$PWD/보정스튜디오.app"
  src="$PWD/Source"
  for brand in 루이엔젤 비너스; do
    for part in 기준.json.gz 윤곽.json.gz 보정기준.md; do
      [[ -s "작업실/학습/$brand/$part" ]] || fail "학습 파일이 없습니다. 전체 ZIP을 새 폴더에 다시 풀어 주세요."
    done
  done
else
  target="$PWD/build/보정스튜디오.app"
  src="$PWD"
  mkdir -p "$PWD/build"
fi
[[ ! -e "$target" && ! -L "$target" ]] || fail "같은 이름의 앱이 있어 기존 앱과 작업실을 유지했습니다. 새로 빌드하려면 별도 폴더를 사용하세요."
[[ -f "$src/main.swift" && -f "$src/Info.plist" && -d "$src/core" ]] || fail "전체 ZIP의 Source 폴더를 확인하세요."
stage=$(mktemp -d "${target:h}/.bojeong.XXXXXXXX")
cleanup_build() {
  if [[ -n "$stage" && -d "$stage" && "$stage" == "${target:h}"/.bojeong.???????? ]]; then
    /bin/rm -rf -- "$stage"
  fi
}
trap cleanup_build EXIT
print '1/3  실행 환경의 무결성을 검사합니다.'
if (( $# == 0 )); then
  (cd "$src" && /usr/bin/shasum -a 256 -c runtime.sha256) || fail "실행 환경이 손상되었습니다. 전체 ZIP을 다시 받아 주세요."
  ditto -x -k "$src/BojeongStudio-Mac.zip" "$stage/runtime"
  source_app="$stage/runtime/보정스튜디오.app"
else
  source_app="${1:A}"
fi
codesign --verify --deep --strict "$source_app" || fail "실행 환경의 서명 검사에 실패했습니다. 빌드를 중단합니다."
out="$stage/보정스튜디오.app"
res="$out/Contents/Resources"
mkdir -p "$res/core" "$out/Contents/MacOS" "$stage/modules"
print '2/3  이 Mac에서 보정스튜디오를 컴파일합니다. 처음에는 몇 분이 걸릴 수 있습니다.'
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
libdir="$(dirname "$(xcrun --find swiftc)")/../lib/swift/macosx"
xcrun swiftc -frontend -c -suppress-warnings -swift-version 5 -target arm64-apple-macosx14.0 -sdk "$SDKROOT" -module-cache-path "$stage/modules" "$src/main.swift" -o "$stage/main.o"
xcrun clang -target arm64-apple-macos14.0 -isysroot "$SDKROOT" -L"$libdir" -L"$SDKROOT/usr/lib/swift" -Wl,-rpath,/usr/lib/swift "$stage/main.o" -o "$out/Contents/MacOS/BojeongStudio"
print '3/3  보정 엔진을 포함하고 새로 빌드한 앱을 검사합니다.'
ditto "$source_app/Contents/Resources/runtime" "$res/runtime"
ditto "$source_app/Contents/Resources/core/models" "$res/core/models"
ditto "$src/core" "$res/core"
cp "$src/Info.plist" "$out/Contents/"
cp "$src/update.pub" "$src/Gyeol.icns" "$res/"
codesign --force --sign - "$out"
codesign --verify --deep --strict "$out"
[[ ! -e "$target" && ! -L "$target" ]] || fail "같은 이름의 앱이 있어 중단했습니다."
mv -n "$out" "$target"
[[ ! -e "$out" ]] || fail "앱을 이동할 수 없습니다. 작업실은 유지됩니다."
print "빌드가 완료되었습니다. Finder에서 열어 주세요."
print -r -- "$target"
