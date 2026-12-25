#!/usr/bin/env bash
# Replaces xtool with the latest release from GitHub. Leaves Swift and the SDK alone.
set -euo pipefail
trap 'printf "\n\033[1;31mStopped at line %s. Copy the text above when you ask for help.\033[0m\n" "$LINENO"' ERR
step() { printf '\n\033[1;36m== %s\033[0m\n' "$1"; }
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"

current="$(xtool --version 2>/dev/null | head -1 || echo 'not installed')"
step "Current: $current"

T="$(mktemp -d)"
step "Downloading the latest xtool"
curl -fL -o "$T/xtool" "https://github.com/xtool-org/xtool/releases/latest/download/xtool-$(uname -m).AppImage"
chmod +x "$T/xtool"
( cd "$T" && ./xtool --appimage-extract >/dev/null )
[ -x "$T/squashfs-root/AppRun" ] || { echo "Unpacking failed."; exit 1; }
chmod -R a+rX "$T/squashfs-root"
$SUDO rm -rf /opt/xtool
$SUDO cp -a "$T/squashfs-root" /opt/xtool
printf '#!/bin/sh\nexec /opt/xtool/AppRun "$@"\n' > "$T/launcher"
$SUDO install -m 755 "$T/launcher" /usr/local/bin/xtool
rm -rf "$T"

new="$(xtool --version 2>/dev/null | head -1 || echo '?')"
step "Now: $new"
if [ "$new" = "$current" ]; then
  printf '\033[1;33mThis is still the newest xtool. There is no fix for the Apple login (-29004) yet.\033[0m\n'
else
  printf '\033[1;32mxtool updated. Go back to XStudio and press Check again.\033[0m\n'
fi
