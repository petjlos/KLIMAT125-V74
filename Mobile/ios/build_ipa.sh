#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo '=== Xcode / iPhoneOS SDK ==='
xcodebuild -version
SDK=$(xcrun --sdk iphoneos --show-sdk-path)
xcrun --sdk iphoneos clang --version
APP="$PWD/build/Payload/KLIMAT125.app"
rm -rf build
mkdir -p "$APP"
cp resources/* "$APP/"
plutil -lint "$APP/Info.plist"
echo '=== Compile arm64 iOS ==='
xcrun --sdk iphoneos clang -arch arm64 -target arm64-apple-ios15.0 -isysroot "$SDK" -fobjc-arc -fblocks -Os main.m KlimatBle.m -framework CoreBluetooth -framework Security -framework UIKit -framework WebKit -framework Foundation -framework CoreGraphics -framework AVFoundation -o "$APP/KLIMAT125"
test -s "$APP/KLIMAT125"
xcrun lipo -verify_arch arm64 "$APP/KLIMAT125"
echo '=== Ad-hoc package (requires device signing) ==='
codesign --force --sign - "$APP"
codesign --verify "$APP"
(cd build && zip -qr KLIMAT125_V79_needs_signing.ipa Payload)
unzip -t build/KLIMAT125_V79_needs_signing.ipa
