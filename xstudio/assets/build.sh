#!/usr/bin/env bash
# Runs an xtool build in the current folder: build.sh xtool dev build --ipa
#
# xtool sets permissions on every file it writes. Some PCs refuse that on Windows drives
# ("Operation not permitted"). Then the project is copied to a Linux folder and built there,
# and only the finished .ipa goes back.
set -u

probe=$(mktemp ./.xstudio-XXXXXX 2>/dev/null) && chmod 700 "$probe" 2>/dev/null
allowed=$?
[ -n "$probe" ] && rm -f "$probe"
[ "$allowed" = 0 ] && exec "$@"

project=$PWD
if grep -Eqs 'path:[[:space:]]*"(\.\./|/)' Package.swift; then
    echo "This PC refuses Linux permissions on this drive, and Package.swift uses a folder outside the project." >&2
    echo "Move that folder into the project, or the whole project to your Linux home folder." >&2
    exit 1
fi
work="${XDG_CACHE_HOME:-$HOME/.cache}/xstudio/$(printf %s "$project" | md5sum | cut -c1-12)/$(basename "$project")"
echo "This drive does not allow Linux permissions. Building in a Linux folder instead."
mkdir -p "$work" || exit 1

# Everything except build output is replaced. .build stays, so the next build is quick.
find "$work" -mindepth 1 -maxdepth 1 ! -name .build -exec rm -rf {} + || exit 1
tar -cf - --exclude=./.build --exclude=./xtool --exclude=./.git . | tar -xf - -C "$work" --no-same-owner
[ "${PIPESTATUS[*]}" = "0 0" ] || { echo "The project could not be copied to Linux." >&2; exit 1; }

cd "$work" || exit 1
"$@"
code=$?

back() {  # writes the contents only, never the permissions
    mkdir -p "$(dirname "$project/$1")" && cat "$1" > "$project/$1.part" && mv -f "$project/$1.part" "$project/$1"
}
if [ -f Package.resolved ] && ! cmp -s Package.resolved "$project/Package.resolved"; then
    back Package.resolved
fi
[ "$code" = 0 ] || exit "$code"
for ipa in xtool/*.ipa; do
    [ -f "$ipa" ] || continue
    back "$ipa" || { echo "The finished app could not be copied to $project/xtool." >&2; exit 1; }
    echo "Saved $project/$ipa"
done
