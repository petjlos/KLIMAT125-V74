#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
SDK=$(xcrun --sdk iphoneos --show-sdk-path)
APP="$PWD/build/Payload/KLIMAT125.app"
rm -rf build; mkdir -p "$APP"; cp resources/* "$APP/"
xcrun --sdk iphoneos clang -arch arm64 -target arm64-apple-ios15.0 -isysroot "$SDK" -fobjc-arc -Os main.m KlimatBle.m -framework CoreBluetooth -framework Security -framework UIKit -framework WebKit -framework Foundation -framework CoreGraphics -framework AVFoundation -o "$APP/KLIMAT125"
codesign --force --sign - "$APP"
(cd build && zip -qr KLIMAT125_V78_needs_signing.ipa Payload)
unzip -t build/KLIMAT125_V78_needs_signing.ipa
