#!/usr/bin/env python3
"""Read-only smoke tests against the ARM64 rootfs. No desktop is started."""
import hashlib, json, os, re, subprocess as sp, sys
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
source,root=map(Path,sys.argv[1:])
assert __debug__ and root.is_mount() and root != Path('/')
def sha(f):
    with f.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()
def check(cmd):
    sp.run(['chroot',root,'/bin/bash','-euc',cmd],env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LC_ALL':'C.UTF-8','HOME':'/nonexistent'},check=True)
for line in (repo/'protected.sha256').read_text().splitlines():
    h,p=line.split()
    assert sha(root/p[1:])==h,p
for line in (repo/'inputs.tsv').read_text().splitlines():
    h,_,p=line.split('\t')
    assert sha(root/p)==h,p
for p in (repo/'overlay').rglob('*'):
    if not p.is_file():continue
    out=root/p.relative_to(repo/'overlay')
    assert sha(p)==sha(out) and out.stat().st_uid==0 and not out.stat().st_mode & 0o022,p
    if p.read_bytes().startswith(b'#!/bin/bash'):
        sp.run(['bash','-n',out],check=True)
        assert out.stat().st_mode & 0o001
    if p.suffix=='.py':compile(p.read_text(),str(p),'exec')
assert not list((root/'home').iterdir())
assert not list((root/'etc/ssh').glob('ssh_host_*'))
assert not list((root/'etc/NetworkManager/system-connections').glob('*'))
assert not (root/'etc/machine-id').exists() or not (root/'etc/machine-id').read_text().strip()
assert all(int(row.split(':')[2]) not in range(1000,60000) for row in (root/'etc/passwd').read_text().splitlines())
packages={}; holds={}
for part in (root/'var/lib/dpkg/status').read_text().split('\n\n'):
    d=dict(re.findall(r'^(Package|Version|Status): (.+)$',part,re.M))
    if d and d['Status'].endswith('ok installed'):
        packages[d['Package']]=d['Version']
        if d['Status'].startswith('hold'): holds[d['Package']]=d['Version']
a=source/'Protected-26.04.1'
assert packages==dict(l.split('\t') for l in (a/'packages.tsv').read_text().splitlines())
expected=[l.split('\t') for l in (a/'kit/L420-锁定清单.tsv').read_text().splitlines()[1:]]
assert holds=={r[1].split(':')[0]:r[2] for r in expected}
assert len(holds)==130
print('Protected files, payload and overlay match. Clean account state.',len(packages),'packages,',len(holds),'holds.',flush=True)
skel=root/'etc/skel'
menus=list((skel/'.local/share/applications').glob('org.gnome.*.desktop'))
keys=json.loads((skel/'.config/vulkan/loader_settings.d/vk_loader_settings.json').read_text())['settings_array'][0]
assert not keys['additional_drivers_use_exclusively']
assert len(menus)==len(keys['app_keys'])==9
for m in menus:
    assert 'DBusActivatable=true' not in m.read_text()
    assert 'Exec=/opt/l420-graphics/gtk-run ' in m.read_text()
assert (root/'etc/systemd/system/multi-user.target.wants/l420-kos-cpu.service').is_file()
assert (skel/'.config/systemd/user/org.gnome.Shell@ubuntu.service.d/95-l420-xwayland.conf').read_bytes()==(root/'opt/l420-native/xwl/persist.conf').read_bytes()
assert b'/run/user/1000/xw\0' in (root/'opt/l420-native/xwl/pilot/libmutter-18.so.0').read_bytes()
check("""
cd /opt/l420-graphics
sha256sum --quiet -c gtk.sha
sha256sum --quiet -c shin.sha
cd /opt/l420-native/xwl
sha256sum --quiet -c server.sha
sha256sum --quiet -c pilot.sha
for n in x11 xwayland assistant gpuinfo status play; do test -x /usr/local/bin/l420-$n; done
test -x /usr/local/libexec/l420-wait-fingerprint
test -x /usr/local/libexec/l420-kos-cpu
test -x /usr/bin/powerprofilesctl
test -x /usr/bin/bwrap
test -x /usr/bin/zenity
export LD_BIND_NOW=1
M=/opt/l420-mali/lib
LD_LIBRARY_PATH=$PWD/pilot:$M LD_PRELOAD=$M/libl420-gbm.so gnome-shell --version
LD_LIBRARY_PATH=$PWD/lib:$M LD_PRELOAD=$M/libl420-gbm.so ./Xwayland -version
cd /opt/l420-native/video
for f in ffprobe ffmpeg ffplay; do LD_LIBRARY_PATH=$PWD/lib ./$f -version | head -1; done
""".replace('export LD_BIND_NOW=1','set -o pipefail\nexport LD_BIND_NOW=1').replace('head -1','sed -n 1p'))
print('GNOME, Xwayland, 9 GTK menu entries, SHIN hashes and video executables OK.')
