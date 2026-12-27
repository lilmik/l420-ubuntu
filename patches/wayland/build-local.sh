#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo 'c6d416e207d4d80d2577c316ce1554062b37f6e8776f81f25fb4f5a3515590f7  wayland_1.24.0.orig.tar.gz'|sha256sum -c -
dir=$(mktemp -d ./build.XXXXXX)
tar xf wayland_1.24.0.orig.tar.gz -C "$dir" --strip-components=1
root=$PWD
cd "$dir"
cat >config.h <<'CONFIG'
#define HAVE_ACCEPT4 1
#define HAVE_XUCRED_CR_PID 0
#define HAVE_BROKEN_MSG_CMSG_CLOEXEC 0
#define HAVE_POSIX_FALLOCATE 1
#define HAVE_MEMFD_CREATE 1
CONFIG
scanner() { wayland-scanner -s "$@"; }
scanner public-code protocol/wayland.xml wayland-protocol.c
scanner client-header -c protocol/wayland.xml wayland-client-protocol-core.h
patch -p1 < "$root/mali-compat.patch"
gcc -o "$root/libwayland-client.so.0" -O2 -D_FORTIFY_SOURCE=2 -fvisibility=hidden -fstack-protector-strong -fPIC -shared -Wl,-z,now,-z,relro,-z,defs,-soname,libwayland-client.so.0 -I. -Isrc $(pkg-config --cflags wayland-client libffi) src/{wayland-client,wayland-util,wayland-os,connection}.c wayland-protocol.c "$root/clean.c" -pthread -l:libffi.so.8
cp COPYING "$root/COPYING"
nm -D "$root/libwayland-client.so.0" | grep -E 'wl_proxy_ref|wl_proxy_unref|wl_proxy_get_refcount|wl_fixes_interface'
