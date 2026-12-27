#!/usr/bin/env python3
"""Grab a screenshot from the Fire TV and pull it locally: tools/shot.py NAME.png"""
import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner
ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
OUT = os.path.join(ROOT, 'logs')
os.makedirs(OUT, exist_ok=True)
name = sys.argv[1] if len(sys.argv) > 1 else 'shot.png'
d = None
for _ in range(6):
    try:
        d = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=20.0)
        if d.connect(rsa_keys=[CryptographySigner(os.path.expanduser('~/.android/adbkey'))], auth_timeout_s=15.0, read_timeout_s=30.0):
            break
    except Exception as e:
        print('retry', type(e).__name__, e); time.sleep(1.5)
else:
    raise SystemExit('connect failed')
d.shell('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png', transport_timeout_s=30.0, read_timeout_s=30.0, timeout_s=40.0)
p = name if name.startswith('/') else os.path.join(OUT, name)
d.pull('/data/local/tmp/shot.png', p)
print('pulled', p, os.path.getsize(p))
d.close()
