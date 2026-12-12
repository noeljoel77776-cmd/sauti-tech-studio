#!/bin/zsh
launchctl bootout "gui/$(id -u)/com.sautistudio.server" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/com.sautistudio.server.plist"
rm -rf "/Applications/Sauti Studio.app"
echo "Removed app + background service (your data in ~/SautiTech/data is kept)."
