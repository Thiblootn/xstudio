#!/usr/bin/env bash
# Installs Swift, usbmuxd and xtool inside WSL. Safe to run again.
set -euo pipefail
step() { printf '\n\033[1;36m== %s\033[0m\n' "$1"; }
fail() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$1"; exit 1; }
trap 'printf "\n\033[1;31mStopped at line %s. Copy the text above when you ask for help.\033[0m\n" "$LINENO"' ERR

command -v apt-get >/dev/null || fail "This distribution has no apt-get. Use Ubuntu."
SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  SUDO="sudo"
  echo "Ubuntu asks for your Linux password. Nothing shows while you type; that is normal."
fi

step "1/4 Packages"
$SUDO apt-get update
$SUDO apt-get install -y curl ca-certificates tar git gnupg unzip zip tzdata pkg-config \
  build-essential libcurl4-openssl-dev libncurses-dev libpython3-dev libsqlite3-dev \
  libxml2-dev libz3-dev libedit2 zlib1g-dev usbmuxd libimobiledevice-utils

step "2/4 Swift"
ENV_FILE="${SWIFTLY_HOME_DIR:-$HOME/.local/share/swiftly}/env.sh"
[ -f "$ENV_FILE" ] && . "$ENV_FILE"
if command -v swift >/dev/null && swift --version 2>&1 | grep -Eq 'Swift version (6\.([4-9]|[1-9][0-9])|[7-9])'; then
  echo "Swift is already installed."
elif command -v swiftly >/dev/null; then
  swiftly install --use latest --assume-yes
else
  T="$(mktemp -d)"
  ( cd "$T"
    curl -fL -O "https://download.swift.org/swiftly/linux/swiftly-$(uname -m).tar.gz"
    tar zxf "swiftly-$(uname -m).tar.gz"
    ./swiftly init --quiet-shell-followup --assume-yes )
  rm -rf "$T"
  . "$ENV_FILE"
fi
hash -r
swift --version

step "3/4 xtool"
T="$(mktemp -d)"
curl -fL -o "$T/xtool" "https://github.com/xtool-org/xtool/releases/latest/download/xtool-$(uname -m).AppImage"
chmod +x "$T/xtool"
# Unpacked, so it also works in WSL without FUSE.
( cd "$T" && ./xtool --appimage-extract >/dev/null )
[ -x "$T/squashfs-root/AppRun" ] || fail "Could not unpack xtool."
chmod -R a+rX "$T/squashfs-root"
$SUDO rm -rf /opt/xtool
$SUDO cp -a "$T/squashfs-root" /opt/xtool
printf '#!/bin/sh\nexec /opt/xtool/AppRun "$@"\n' > "$T/launcher"
$SUDO install -m 755 "$T/launcher" /usr/local/bin/xtool
rm -rf "$T"

step "4/4 Check"
bash -lc 'command -v swift && command -v xtool && xtool --version' \
  || fail "swift or xtool is not in your PATH."
printf '\n\033[1;32mDone. Go back to XStudio.\033[0m\n'
