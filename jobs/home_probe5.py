"""Measure HOME redirect latency to altvOS and dump the raw ActivityManager log around it."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

NOISE = "CdaBased|Diebus|PeriodicMetric|chatty|AlexaFocus|AppStateReporter|AmazonWindowMetrics|PackageRecency|MouseModeService|blackbird|client.metrics|WifiService|ntp|Asset"


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def focus():
    return rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 60.0).strip()


def wait_alt(max_s=12.0):
    t0 = time.time()
    seen = None
    while time.time() - t0 < max_s:
        f = focus()
        dt = time.time() - t0
        print(f'  +{dt:.2f}s {f}', flush=True)
        if 'com.altvos' in f and 'LauncherActivity' in f:
            seen = dt
            break
        time.sleep(0.3)
    return seen


def dump_log(tag, secs=20.0):
    out = rlong(f"logcat -d -v time | grep -viE '{NOISE}' | tail -120", 60.0)
    print(f'-- logcat {tag}:\n{out}', flush=True)


def main():
    base.run('input keyevent KEYCODE_WAKEUP')

    print('== HOME resolution facts', flush=True)
    print(rlong('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME', 30.0).strip(), flush=True)
    print(rlong('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME -p com.altvos', 30.0).strip(), flush=True)
    print('-- amazon launcher HOME filter', flush=True)
    print(rlong('dumpsys package com.amazon.tv.launcher | grep -n -iE "priority|category.HOME|custom_home" | head -20', 30.0).strip(), flush=True)
    print('-- altvos HOME filter', flush=True)
    print(rlong('dumpsys package com.altvos | grep -n -iE "priority|category.HOME|LauncherActivity" | head -20', 30.0).strip(), flush=True)

    print('== old logcat around 23:37:2x-3x (last timing test)', flush=True)
    print(rlong("logcat -d -v time | grep -E '23:37:(2[5-9]|3[0-9])' | grep -viE 'CdaBased|Diebus|PeriodicMetric|chatty|AlexaFocus|AppStateReporter|AmazonWindowMetrics|PackageRecency|MouseModeService|blackbird|client.metrics' | head -80", 60.0).strip(), flush=True)

    print('== current focus', focus(), flush=True)

    print('== test A: HOME while altvOS is focused', flush=True)
    rlong('am start -n com.altvos/.LauncherActivity', 30.0)
    time.sleep(1.5)
    print('focus pre:', focus(), flush=True)
    rlong('logcat -c', 20.0)
    t_press = time.time()
    rlong('input keyevent KEYCODE_HOME', 20.0)
    print(f'HOME sent (+{time.time() - t_press:.2f}s)', flush=True)
    seen = wait_alt(12.0)
    print('altvOS focused after', seen, flush=True)
    dump_log('A')

    print('== test B: launch Downloader, then HOME', flush=True)
    rlong('am start -n com.altvos.settings/.SettingsActivity 2>&1 | head -3', 30.0)
    for pkg in ('com.esaba.downloader', 'com.amazon.firetv.youtube'):
        out = rlong(f'monkey -p {pkg} -c android.intent.category.LEANBACK_LAUNCHER 1 2>&1 | tail -2', 30.0)
        print(pkg, '->', out.strip().replace('\n', ' | '), flush=True)
        time.sleep(2.0)
        f = focus()
        print('focus:', f, flush=True)
        if 'com.altvos' not in f and 'launcher' not in f:
            break
    rlong('logcat -c', 20.0)
    t_press = time.time()
    rlong('input keyevent KEYCODE_HOME', 20.0)
    print(f'HOME sent (+{time.time() - t_press:.2f}s)', flush=True)
    seen = wait_alt(12.0)
    print('altvOS focused after', seen, flush=True)
    dump_log('B')

    print('== test C: while app on screen, bring Amazon home to front via am start (no HOME key)', flush=True)
    rlong('am start -n com.esaba.downloader/.MainActivity 2>&1 | head -2', 30.0)
    rlong('monkey -p com.esaba.downloader -c android.intent.category.LEANBACK_LAUNCHER 1 2>&1 | tail -1', 30.0)
    time.sleep(2.0)
    print('focus before:', focus(), flush=True)
    rlong('logcat -c', 20.0)
    t0 = time.time()
    rlong('am start -n com.amazon.tv.launcher/.ui.HomeActivity_vNext', 30.0)
    seen = wait_alt(12.0)
    print('altvOS focused after', seen, flush=True)
    dump_log('C')

    print('== final', focus(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
