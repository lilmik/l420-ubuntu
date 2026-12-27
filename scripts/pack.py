#!/usr/bin/env python3
"""Package an offline R2 copy using the existing 4Kn kit and installer guards."""
import hashlib,os,sys,subprocess as sp,shutil,ast
from pathlib import Path
os.umask(0o077)
src,root,out=[Path(s).resolve() for s in sys.argv[1:]]
a=src/'Protected-26.04.1'
base=next(a.glob('*.img'))
assert __debug__ and base.is_file() and root.is_file() and root.stat().st_size==16*1024**3
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert base.stat().st_size==17718837248
assert digest(base)=='035fb50678d48b527074cee54d629fbf65b11ffcde25f4865206f3e4320f199e'
sp.run(['sha256sum','--quiet','-c','kit.sha256'],cwd=a/'kit',check=True)
out.mkdir()
kit=out/'kit';kit.mkdir()
img=out/'L420-Ubuntu26.04.1-Kylin5.4-R2-4Kn.img'
zst=kit/(img.name+'.zst')
start=537919488
with base.open('rb') as old,img.open('xb') as new,root.open('rb') as r:
    for _ in range(start//(1024**2)):
        new.write(old.read(1024**2))
    assert new.tell()==start
    old.seek(root.stat().st_size,1)
    shutil.copyfileobj(r,new,4*1024**2)
    shutil.copyfileobj(old,new)
assert base.stat().st_size==img.stat().st_size
print('IMG assembled. Compressing',img.name,flush=True)
with sp.Popen(['zstd','-q','-T8','-5',img,'-o',zst]) as z:
    raw=digest(img)
    ext=digest(root)
    assert z.wait()==0
packed=digest(zst)
for f,val in [(img,raw),(zst,packed)]: (kit/(f.name+'.sha256')).write_text(val+'  '+f.name+'\n')
print('Checksums',raw,ext,packed,zst.stat().st_size,flush=True)
for f in (a/'kit').iterdir():
    if f.suffix in ('.py','.txt','.tsv'):
        shutil.copyfile(f,kit/f.name)
for name in ('test_stream.py','test_reinstall.py','packages.tsv'):
    shutil.copyfile(a/name,out/name)
cfg=kit/'install.py'
text=cfg.read_text()
before=ast.parse(text)
args={node.targets[0].id:node.value.value for node in before.body if isinstance(node,ast.Assign)
      and isinstance(node.value,ast.Constant) and isinstance(node.targets[0],ast.Name)}
for name,val in [('RAW',raw),('BASE_HASH',ext),('ZSUM',packed),('ZSIZE',zst.stat().st_size)]:
    needle=str(args[name]);assert text.count(needle)==1
    text=text.replace(needle,str(val))
assert text.count(base.name+'.zst')==1
text=text.replace(base.name+'.zst',zst.name).replace('升级保护版 4Kn','R2 升级保护版 4Kn')
compile(text,'install.py','exec')
cfg.write_text(text)
notes=Path(__file__).resolve().parents[1]/'docs/R2.txt'
# Keep the same pre-install notice in both sets of write instructions.
notice=notes.read_text().split('\n\n',2)[1]
if not notice.startswith('【安装前先更新 BIOS 和海思固件】') or 'hwfirmware -v' not in notice:
    raise ValueError('Missing firmware notice in docs/R2.txt')
for name in ['02-写入内置盘.txt','03-重装Ubuntu.txt']:
    p=kit/name
    p.write_text('R2 · Ubuntu 26.04.1 · 麒麟 5.4 · 请勿混用其他版本文件\n\n'+notice+'\n\n'+p.read_text())
shutil.copyfile(notes,kit/'00-请先读-R2.txt')
entries=sorted(f for f in kit.iterdir() if f.suffix in ('.txt','.tsv','.py','.sha256'))
(kit/'kit.sha256').write_text(''.join(digest(f)+'  '+f.name+'\n' for f in entries))
sp.run(['sha256sum','--quiet','-c','kit.sha256'],cwd=kit,check=True)
print('Kit prepared for offline tests',kit,flush=True)
