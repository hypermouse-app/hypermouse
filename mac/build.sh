#!/bin/zsh
# Builds Hypermouse.app with the Swift compiler from Apple's Command Line Tools (xcode-select --install). No Xcode needed.
set -e
cd "$(dirname "$0")"
APP=build/Hypermouse.app
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -O -parse-as-library -swift-version 5 -target "$(uname -m)-apple-macos13.0" -o "$APP/Contents/MacOS/Hypermouse" \
  Core.swift Engine.swift UI.swift Strings.swift Test.swift
iconutil -c icns icon.iconset -o "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>io.github.dazfasta.Hypermouse</string>
  <key>CFBundleName</key><string>Hypermouse</string>
  <key>CFBundleDisplayName</key><string>Hypermouse</string>
  <key>CFBundleExecutable</key><string>Hypermouse</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.1.7</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSHumanReadableCopyright</key><string>GPL-3.0-or-later</string>
</dict></plist>
PLIST
# Sign: with a local signing identity if you made one (keeps macOS permissions across rebuilds), otherwise ad-hoc.
KC=~/Library/Keychains/hypermouse-signing.keychain-db
if [[ -f $KC && -n "$HM_SIGN_PASS" ]]; then
  security unlock-keychain -p "$HM_SIGN_PASS" $KC
  H=$(security find-certificate -c "Hypermouse Local Signing" -Z $KC | awk '/SHA-1/{print $3}')
  codesign --force --deep --keychain $KC --sign "$H" "$APP"
else
  codesign --force --deep --sign - "$APP"
fi
echo "built $APP"
