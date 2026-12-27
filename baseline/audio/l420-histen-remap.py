"""Use Kylin's own remap module. Run once per Histen sink, without taking over other devices."""
import os
import re
import subprocess as sp
import sys
import time
from pathlib import Path

PHYSICAL = 'alsa_output.platform-sound_DA_combine_v5.analog-stereo'
HISTEN = 'histen_sink'
ROUTE = 'l420_speaker'
PA = '/opt/l420-v4/pa'
SOCKET = Path(os.environ['XDG_RUNTIME_DIR']) / 'pulse/native'
ENV = dict(os.environ, LC_ALL='C', PULSE_SERVER='unix:' + str(SOCKET),
           LD_LIBRARY_PATH=PA + '/lib:' + PA + '/modules:/opt/l420-audio/lib')
ENV.pop('PULSE_SINK', None)
PACTL = PA + '/bin/pactl'

def ctl(*args):
    result = sp.run([PACTL, *args], env=ENV, timeout=5, capture_output=True,
                    text=True, errors='replace')
    if result.returncode:
        raise RuntimeError(args[0] + ': ' + result.stderr.strip()[:250])
    return result.stdout.strip()

def default():
    for line in ctl('info').splitlines():
        if line.startswith('Default Sink: '):
            return line.split(': ', 1)[1]
    raise RuntimeError('No default sink yet')

def sinks():
    devices = {}
    for section in re.split(r'(?m)^Sink #', ctl('list', 'sinks'))[1:]:
        name = re.search(r'(?m)^\s*Name: (\S+)', section)
        master = re.search(r'device\.master_device = "([^"]+)"', section)
        owner = re.search(r'(?m)^\s*Owner Module: (\d+)', section)
        if name:
            devices[name[1]] = (section.splitlines()[0], master[1] if master else None,
                                owner[1] if owner else None)
    return devices

def owned(devices):
    if ROUTE not in devices or devices[ROUTE][1] != HISTEN:
        return False
    for line in ctl('list', 'short', 'modules').splitlines():
        fields = line.split()
        if (fields[:2] == [devices[ROUTE][2], 'module-remap-sink']
                and 'sink_name=' + ROUTE in fields and 'master=' + HISTEN in fields):
            return True
    return False

def configure(devices):
    old = default()
    if old not in (PHYSICAL, HISTEN, ROUTE):
        print('Preserving selected external output; waiting for the internal output.')
        return False
    existing = ROUTE in devices
    if existing and not owned(devices):
        raise RuntimeError('Output name already taken by a different route; leaving it untouched')
    created = None
    try:
        if not existing:
            created = ctl('load-module', 'module-remap-sink', 'sink_name=' + ROUTE,
                          'master=' + HISTEN, 'channels=2', 'rate=48000', 'format=s32le',
                          'sink_properties=device.description=L420-Histen')
            devices = sinks()
            if not owned(devices) or devices[ROUTE][2] != created:
                raise RuntimeError('Unexpected module or master after load')
        now = default()
        if now in (PHYSICAL, HISTEN):
            ctl('set-default-sink', ROUTE)
        elif now != ROUTE:
            return False
        if default() != ROUTE:
            raise RuntimeError('Default output selection failed')
        print(('Adopted' if existing else 'Loaded'), 'module', devices[ROUTE][2],
              'default=l420_speaker -> histen_sink -> DA_combine_v5')
        return True
    except Exception:
        if created and created.isdecimal():
            current = sinks()
            if owned(current) and current[ROUTE][2] == created:
                if default() == ROUTE and old in current and old != ROUTE:
                    ctl('set-default-sink', old)
                ctl('unload-module', created)
        raise

def run():
    print('Waiting for Kylin PulseAudio and Huawei Histen.')
    while not SOCKET.is_socket():
        time.sleep(.5)
    # Listen before checking so that newly created sinks cannot be missed.
    proc = sp.Popen([PACTL, 'subscribe'], env=ENV, stdout=sp.PIPE, text=True,
                    errors='replace')
    configured = None
    waiting_external = False
    try:
        while True:
            devices = sinks()
            hi = devices.get(HISTEN)
            if not hi or hi[1] != PHYSICAL or PHYSICAL not in devices:
                configured = None
                waiting_external = False
                if proc.poll() is not None:
                    raise RuntimeError('Audio server disconnected during startup')
                time.sleep(.6)
                continue
            if hi[0] != configured:
                if not waiting_external or default() in (PHYSICAL, HISTEN, ROUTE):
                    if configure(devices):
                        configured = hi[0]
                        waiting_external = False
                    else:
                        waiting_external = True
            # Do not repeatedly reset the user's selection or volume while PA is running.
            for event in proc.stdout:
                if (" on sink #" in event and ("'new'" in event or "'remove'" in event)
                        or waiting_external and ' on server ' in event):
                    break
            else:
                raise RuntimeError('PulseAudio disconnected; waiting for a new server')
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=3)

if __name__ == '__main__':
    try:
        run()
    except (OSError, RuntimeError, sp.SubprocessError) as exc:
        print('L420 route:', exc, file=sys.stderr)
        sys.exit(1)
