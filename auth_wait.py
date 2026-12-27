import os, sys, time, threading
KEY = os.path.expanduser('~/.android/adbkey')
ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(ROOT, 'auth_status.log')
_lock = threading.Lock()

def log(msg):
    line = time.strftime('%H:%M:%S ') + msg
    with _lock:
        with open(LOG, 'a') as f:
            f.write(line + '\n')

def attempt(ip, wait_s):
    from adb_shell.adb_device import AdbDeviceTcp
    from adb_shell.auth.sign_cryptography import CryptographySigner
    log(f'[connect] {ip}:5555 starting (waiting up to {wait_s:.0f}s for approval)')
    dev = AdbDeviceTcp(ip, 5555, default_transport_timeout_s=5.0)
    def prompt_sent(_dev):
        log(f'[prompt] public key sent to {ip}:5555 -- "Allow USB debugging?" should be on that TV now')
    try:
        ok = dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=wait_s,
                         read_timeout_s=30.0, auth_callback=prompt_sent)
        log(f'[connected] {ip}:5555 ok={ok}')
        out = dev.shell('getprop ro.product.model; getprop ro.product.name; getprop ro.serialno; getprop ro.build.version.release')
        if isinstance(out, bytes):
            out = out.decode('utf-8', 'replace')
        log(f'[shell] {ip} -> {out.strip()!r}')
        with open(os.path.join(ROOT, f'authorized_{ip}.ok'), 'w') as f:
            f.write(out)
        try:
            dev.close()
        except Exception:
            pass
    except Exception as e:
        log(f'[error] {ip}: {type(e).__name__}: {e}')

if __name__ == '__main__':
    ip = sys.argv[1]
    wait_s = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
    attempt(ip, wait_s)
