#!/bin/bash
# Run only in a new user and mount namespace.
set -euo pipefail
umask 022
test "$(id -u)" = 0
test -f "$1" && ! test -L "$1" || exit 1
project=$(realpath "$2")
scripts=$(dirname "$(realpath "$0")")
mount --make-rprivate /
mnt=$(mktemp -d)
trap 'if mountpoint -q "$mnt"; then umount "$mnt"; fi; rmdir "$mnt"' EXIT
opts=nodev,nosuid
if [[ "$3" == verify ]]; then opts=ro,$opts; fi
"${FUSE2FS:-fuse2fs}" -o "$opts" "$1" "$mnt"
mountpoint -q "$mnt"
case "$3" in
  integrate) python3 -I "$scripts/integrate.py" "$project" "$mnt"; sync -f "$mnt" ;;
  verify) python3 -I "$scripts/verify.py" "$project" "$mnt" ;;
  *) exit 2 ;;
esac
umount "$mnt"
