"""Read-only probe of batch 2 candidate package state."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

CAND = [
    'com.amazon.avod','com.amazon.firetv.youtube','com.amazon.bueller.music','com.amazon.bueller.photos',
    'com.amazon.aria','com.amazon.avls.experience','com.aot.filelinked','com.esaba.downloader',
    'com.amazon.alexa.externalmediaplayer.fireos','com.amazon.avl.ftv','com.amazon.alexashopping',
    'com.amazon.tv.forcedotaupdater.v2','com.amazon.device.software.ota','com.amazon.device.software.ota.override',
    'com.amazon.device.rdmapplication','com.amazon.dcp','com.amazon.device.bluetoothdfu','com.amazon.connectivitycontroller',
    'com.amazon.tv.easyupgrade','com.amazon.tv.csapp','com.amazon.ftvads.deeplinking',
]

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    base.run('input keyevent KEYCODE_WAKEUP')
    enabled = set()
    for l in rlong('pm list packages -e').splitlines():
        if l.startswith('package:'): enabled.add(l[8:].strip())
    disabled = set()
    for l in rlong('pm list packages -d').splitlines():
        if l.startswith('package:'): disabled.add(l[8:].strip())
    allp = enabled | disabled
    for p in CAND:
        st = 'enabled' if p in enabled else ('disabled' if p in disabled else 'ABSENT')
        print(f'{st:9} {p}', flush=True)
    print('== who owns ota/update uid ==', flush=True)
    for p in ['com.amazon.device.software.ota','com.amazon.device.software.ota.override','com.amazon.device.rdmapplication','com.amazon.tv.forcedotaupdater.v2','com.amazon.dcp','com.amazon.connectivitycontroller','com.amazon.device.bluetoothdfu']:
        if p in allp:
            out = rlong(f'dumpsys package {p} | grep -E "userId=|codePath=" | head -3').strip().replace('\n',' | ')
            print(f'{p}: {out}', flush=True)
    base.drop()

if __name__ == '__main__':
    main()
