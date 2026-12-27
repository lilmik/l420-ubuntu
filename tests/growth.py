#!/usr/bin/env python3
"""Grow only a disposable copy of the filesystem. No block device I/O."""
import os, sys, hashlib, tempfile, subprocess as sp
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from kit import install as installer
src=Path(sys.argv[1]).resolve()
assert __debug__ and src.is_file()
with tempfile.TemporaryDirectory(dir='.') as d:
    dst=Path(d)/'growth-test.ext4'
    sp.run(['cp','--sparse=always','--reflink=auto',src,dst],check=True)
    blocks=installer.root_blocks(254577475584)
    assert blocks * installer.S == int(236.5 * 2**30)
    os.truncate(dst,blocks*installer.S)
    sp.run(['e2fsck','-fn',dst],check=True)
    sp.run(['resize2fs',dst,str(blocks)],check=True)
    sp.run(['e2fsck','-fn',dst],check=True)
    with dst.open('rb') as fd:
        assert installer.root_size(fd.fileno())==blocks
    for f in ('/boot/grub/grub.cfg','/etc/l420-release','/opt/l420-native/xwl/pilot.sha'):
        def read(fs):return sp.check_output(['debugfs','-R','cat '+f,fs])
        before=read(src)
        assert before and read(dst)==before
    print('236.5 GiB growth, fsck, GRUB, release and pilot checksum file OK')
