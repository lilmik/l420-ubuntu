#!/usr/bin/python3
import os,gi,ctypes
ctypes.CDLL(None).prctl(4,0,0,0,0)
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,GLib
w=Gtk.Window(title="L420 · 图形检测")
w.set_default_size(290,90)
w.set_child(Gtk.Label(label="GTK 4 · L420"))
loop=GLib.MainLoop()
def close():
    print("backend",w.get_renderer().__gtype__.name)
    print("surface",w.get_surface().__gtype__.name)
    print("mapped",w.get_mapped())
    for f in os.listdir('/proc/self/fd'):
        try:
            target=os.readlink('/proc/self/fd/'+f)
            if target.startswith(('/dev/mali','/dev/dri')): print('device',target)
        except OSError: pass
    w.destroy()
    loop.quit()
    return False
w.present()
GLib.timeout_add(820,close)
loop.run()
