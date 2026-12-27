"""Reject unresolved links, binary artifacts and unreviewed large files in the index."""
import subprocess as sp, re
from pathlib import Path
paths=sp.check_output(['git','ls-files','-z']).decode().strip('\0').split('\0')
for name in paths:
    f=Path(name)
    assert not f.is_symlink() and f.stat().st_size<256*1024,name
    text=f.read_text(encoding="utf-8")
    assert '\0' not in text and chr(167) not in text, name
    if f.suffix=='.md':
        for dest in re.findall(r'\]\(([^)]+)\)',text):
            if not dest.startswith('https://'):
                assert (f.parent/dest).exists(),(name,dest)
    if f.suffix=='.py':compile(text,name,'exec')
    if text.startswith('#!/bin/bash') or f.suffix=='.sh':sp.run(['bash','-n',name],check=True)
print('Verified',len(paths),'tracked files and local Markdown links.')
