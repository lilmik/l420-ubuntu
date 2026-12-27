#!/bin/bash
# Only operate on regular files in a new directory. No device writing or deployment.
set -euo pipefail
umask 077
[[ $# == 2 && $UID != 0 && $(uname -m) == aarch64 ]] || {
  echo "usage: bash scripts/build.sh /path/to/L420-Ubuntu-26.04 /new/output-directory (ARM64 user)" >&2; exit 2; }
repo=$(dirname "$(dirname "$(realpath "$0")")")
project=$(realpath "$1")
image="$project/Protected-26.04.1/L420-Ubuntu26.04.1-Kylin5.4-Protected-4Kn.img"
test -f "$image"
mkdir -- "$2"
work=$(realpath "$2")
if [[ -z ${FUSE2FS:-} && -x "$project/update-policy/clean/tools/usr/bin/fuse2fs" ]];then
  export FUSE2FS="$project/update-policy/clean/tools/usr/bin/fuse2fs"
fi
cd "$work"
echo "035fb50678d48b527074cee54d629fbf65b11ffcde25f4865206f3e4320f199e  $image" | sha256sum -c -
dd if="$image" of=r2.ext4 bs=4M iflag=skip_bytes,count_bytes skip=537919488 count=17179869184 conv=sparse,excl status=none
unshare -Urm bash "$repo/scripts/mount-stage.sh" r2.ext4 "$project" integrate
# Record a completed offline check after the last writable mount for resize2fs.
e2fsck -fp r2.ext4
e2fsck -fn r2.ext4
unshare -Urm bash "$repo/scripts/mount-stage.sh" r2.ext4 "$project" verify
python3 -I "$repo/scripts/pack.py" "$project" "$work/r2.ext4" "$work/release"
bash "$repo/tests/kit.sh" "$work/release" "$work/r2.ext4"
echo "Local kit ready at $work/release/kit"
