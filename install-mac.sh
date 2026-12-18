#!/bin/bash
# Sets up (or updates) ShuttlePRO on macOS. Run from the app folder: bash install-mac.sh
set -e
cd "$(dirname "$0")"; D="$(pwd)"
pkill -f "$D/shuttle.py" 2>/dev/null || true
[ -d venv ] || python3 -m venv venv
./venv/bin/pip install -q --disable-pip-version-check -r requirements.txt
if [ -f config.json ] && ! grep -q '"auto_switch"' config.json; then mv -f config.json config.old.json; fi
# Build a small app in ~/Applications with the ShuttlePRO icon.
APP="$HOME/Applications/ShuttlePRO.app"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/ShuttlePRO" <<SH
#!/bin/bash
cd "$D" && exec "$D/venv/bin/python" "$D/shuttle.py"
SH
chmod +x "$APP/Contents/MacOS/ShuttlePRO"
cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict>
<key>CFBundleName</key><string>ShuttlePRO</string><key>CFBundleExecutable</key><string>ShuttlePRO</string>
<key>CFBundleIdentifier</key><string>local.shuttlepro</string><key>CFBundleIconFile</key><string>icon</string>
<key>LSUIElement</key><true/></dict></plist>
PL
TMP=$(mktemp -d); mkdir "$TMP/icon.iconset"
for s in 16 32 64 128 256 512; do sips -z $s $s icon_large.png --out "$TMP/icon.iconset/icon_${s}x${s}.png" >/dev/null 2>&1 || true; done
iconutil -c icns "$TMP/icon.iconset" -o "$APP/Contents/Resources/icon.icns" 2>/dev/null || true
rm -rf "$TMP"; touch "$APP"
open "$APP"
echo "Done. ShuttlePRO is in ~/Applications and in the menu bar."
