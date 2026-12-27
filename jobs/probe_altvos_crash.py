"""Fetch the full FATAL EXCEPTION block for com.altvos."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base


def r(cmd, secs=60.0):
    dev = base.ensure()
    out = dev.shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 30.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    print('== crash buffer raw', flush=True)
    print(r('logcat -b crash -d -v time').strip(), flush=True)
    print('== relaunch and capture head of fatal', flush=True)
    r('logcat -c; logcat -b crash -c')
    r('am start -n com.altvos/.LauncherActivity')
    time.sleep(3.0)
    print(r("logcat -d -v time | grep -n -A 40 'FATAL EXCEPTION' | head -80", 90.0).strip(), flush=True)
    print('== main logcat around launch (all altvos lines)', flush=True)
    print(r("logcat -d -v time | grep -iE 'altvos' | head -60", 90.0).strip(), flush=True)
    print('== manifest dump', flush=True)
    print(r('dumpsys package com.altvos | sed -n "/Activity Resolver Table/,/Service Resolver Table/p" | head -60', 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
