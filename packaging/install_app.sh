#!/bin/zsh
# Installs "Sauti Studio.app" in /Applications + a background service that keeps the autopilot running 24/7.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="/Applications/Sauti Studio.app"
LABEL="com.sautistudio.server"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PORT=$(grep -E '^PORT=' "$ROOT/.env" 2>/dev/null | cut -d= -f2); PORT=${PORT:-8800}

echo "→ icon"
"$ROOT/.venv/bin/python" "$ROOT/packaging/make_icon.py" "$ROOT/packaging/build" >/dev/null

echo "→ background service"
mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>$ROOT/.venv/bin/uvicorn</string><string>app.main:app</string>
    <string>--host</string><string>0.0.0.0</string><string>--port</string><string>$PORT</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>$ROOT/data/server.log</string>
  <key>StandardErrorPath</key><string>$ROOT/data/server.log</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
pkill -f "uvicorn app.main:app" 2>/dev/null || true
sleep 1
launchctl bootstrap "gui/$(id -u)" "$PLIST"

echo "→ app bundle"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$ROOT/packaging/build/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<IP
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Sauti Studio</string>
  <key>CFBundleDisplayName</key><string>Sauti Studio</string>
  <key>CFBundleIdentifier</key><string>com.sautistudio.app</string>
  <key>CFBundleVersion</key><string>2.0</string>
  <key>CFBundleShortVersionString</key><string>2.0</string>
  <key>CFBundleExecutable</key><string>SautiStudio</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
</dict></plist>
IP
cat > "$APP/Contents/MacOS/SautiStudio" <<LS
#!/bin/zsh
URL="http://localhost:$PORT"
# make sure the background service is running
if ! curl -s -m 2 "\$URL/api/ping" >/dev/null; then
  launchctl kickstart -k "gui/\$(id -u)/$LABEL" 2>/dev/null || launchctl bootstrap "gui/\$(id -u)" "$PLIST"
  for i in {1..40}; do curl -s -m 1 "\$URL/api/ping" >/dev/null && break; sleep 0.5; done
fi
# open as its own app window (Chrome app mode), else default browser
if [ -d "/Applications/Google Chrome.app" ]; then
  open -na "Google Chrome" --args --app="\$URL" --user-data-dir="$ROOT/data/app-window" --window-size=1360,900 --no-first-run --no-default-browser-check
else
  open "\$URL"
fi
LS
chmod +x "$APP/Contents/MacOS/SautiStudio"
codesign --force --deep -s - "$APP" 2>/dev/null || true
touch "$APP"
for i in {1..30}; do curl -s -m 1 "http://localhost:$PORT/api/ping" >/dev/null && break; sleep 0.5; done
curl -s -m 2 "http://localhost:$PORT/api/ping" >/dev/null && echo "✓ Sauti Studio installed — open it from Applications/Launchpad. Autopilot runs in the background 24/7." || echo "⚠️ service didn't answer; see $ROOT/data/server.log"
