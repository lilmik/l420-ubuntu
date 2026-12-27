#!/usr/bin/env python3
"""Stage the previously tested L420 pieces in a private, mounted image copy."""
from pathlib import Path
import hashlib, os, sys, shutil, json, subprocess as sp, stat
repo = Path(__file__).resolve().parents[1]
project, root = map(lambda p: Path(p).resolve(), sys.argv[1:])
assert __debug__ and os.getuid() == 0 and root.is_mount() and root != Path('/')
assert 'Ubuntu 26.04.1 LTS' in (root/'usr/lib/os-release').read_text()
assert '5.4.96-40-kr9a0' in (root/'boot/grub/grub.cfg').read_text()
os.umask(0o022)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def write(p, data, mode=0o644):
    assert root in p.parents and not p.is_symlink() and not p.exists(), p
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as out:
        out.write(data.encode() if isinstance(data,str) else data)
    p.chmod(mode)

def symlink(p, target):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.symlink_to(target)

for f in sorted((repo/'overlay').rglob('*')):
    if f.is_file():
        assert not f.is_symlink()
        write(root/f.relative_to(repo/'overlay'), f.read_bytes(),
              0o755 if f.stat().st_mode & stat.S_IXUSR else 0o644)
for row in (repo/'inputs.tsv').read_text().splitlines():
    digest, rel, dest = row.split('\t')
    f = project/rel
    assert f.is_file() and not f.is_symlink() and sha(f) == digest, rel
    write(root/dest, f.read_bytes(), 0o644 if dest.endswith('.deb') else 0o755)
    assert sha(root/dest) == digest

native=root/'opt/l420-native'
x=native/'xwl'
skel=root/'etc/skel'
app=skel/'.local/share/applications'
lib=root/'opt/l420-mali/lib/libmutter-18.so.0'
assert sha(lib)=='827eb30aac8a2f4db93aa0df5e49ef9602eb9be5122fb76e341d03bd46ab7f7f'
assert sha(root/'usr/bin/Xwayland')=='9b6e99c69c66b30bf203f55c132e2c4df2afba2c67b7c703d5a8cecceb886eb9'

def redirect(data, old, new):
    assert len(old) >= len(new) and data.count(old) == 1
    return data.replace(old,new.ljust(len(old),b'\0'))

# Fixed length upstream paths. Use only under the tested UID and runtime dir.
write(x/'pilot'/lib.name, redirect(lib.read_bytes(),b'/usr/bin/Xwayland\0',b'/run/user/1000/xw\0'))
for name in ('libGL.so.1','libGLX_mesa.so.0'):
    write(x/'glx'/name, redirect((x/'zink'/name).read_bytes(), b'/usr/share/drirc.d\0', b'/run/user/1000/lx\0'))
files=['Xwayland','lib/libwayland-client.so.0','/opt/l420-mali/lib/libl420-gbm.so','/opt/l420-mali/lib/libmali.so.0.23.0']
def manifest(names,path):
    def item(name):
        f=root/name[1:] if name.startswith('/') else x/name
        return sha(f)+'  '+name+'\n'
    write(path,''.join(map(item,names)))
manifest(files,x/'server.sha')
manifest(files+['/usr/bin/Xwayland','/opt/l420-mali/launch','/opt/l420-mali/lib/'+lib.name,
                'pilot/'+lib.name,'launcher','/usr/bin/gnome-shell'], x/'pilot.sha')
write(skel/'.config/systemd/user/org.gnome.Shell@ubuntu.service.d/95-l420-xwayland.conf',
      (x/'persist.conf').read_bytes())
for cmd, exe in {'x11':'xwl/x11','xwayland':'xwl/trial','play':'video/play',
                 'assistant':'bin/assistant','gpuinfo':'bin/gpu','status':'bin/status'}.items():
    symlink(root/'usr/local/bin'/('l420-'+cmd), '/opt/l420-native/'+exe)
symlink(root/'etc/systemd/system/multi-user.target.wants/l420-kos-cpu.service','../l420-kos-cpu.service')
symlink(root/'opt/l420-graphics/gtk/libc_secshared.so','/opt/l420-mali/lib/libc_secshared.so')
targets={'Nautilus':'nautilus','Ptyxis':'ptyxis','TextEditor':'gnome-text-editor',
         'Settings':'gnome-control-center','Calculator':'gnome-calculator','clocks':'gnome-clocks',
         'Loupe':'loupe','baobab':'baobab','font-viewer':'gnome-font-viewer'}
keys=[]
for name,exe in targets.items():
    desk='org.gnome.'+name+'.desktop'
    lines=[]
    for line in (root/'usr/share/applications'/desk).read_text().splitlines():
        if line.startswith('DBusActivatable='):
            line='DBusActivatable=false'
        if line.startswith('Exec='):
            cmd,_,args=line[5:].partition(' ')
            assert cmd in (exe,'/usr/bin/'+exe)
            line=('Exec=/opt/l420-graphics/gtk-run '+exe+' '+args).rstrip()
        lines.append(line)
    assert any(s.startswith('Exec=') for s in lines)
    write(app/desk,'\n'.join(lines)+'\n')
    keys.append(sp.check_output(['chroot',root,'/usr/bin/realpath','-e','/usr/bin/'+exe],text=True).strip())
settings={'file_format_version':'1.0.1','settings_array':[{'app_keys':keys,
          'additional_drivers_use_exclusively':False,
          'additional_drivers':[{'path':'/usr/local/share/l420/mali_vulkan.json'}]}]}
write(skel/'.config/vulkan/loader_settings.d/vk_loader_settings.json',json.dumps(settings,indent=2)+'\n')
for f in [*app.glob('*.desktop'),*(repo/'overlay/usr/local/share/applications').glob('*.desktop')]:
    sp.run(['desktop-file-validate',f],check=True)
for cmd,path in [('update-mime-database','mime'),('update-desktop-database','applications')]:
    sp.run([cmd,root/'usr/local/share'/path],check=True)
write(root/'etc/l420-release','L420 Ubuntu 26.04.1 R2 · 5.4.96-40-kr9a0\n')
print('R2 installed into offline staging filesystem. No accounts or host keys added.')
