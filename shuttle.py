"""ShuttlePRO driver: device input -> key presses, with a browser settings page
and a tray icon. Runs on Windows and macOS.

  python shuttle.py               start (tray icon + settings page)
  python shuttle.py --no-browser  start without opening the page
"""
import json, os, sys, time, threading, webbrowser, subprocess, shutil, copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hid
from pynput.keyboard import Controller, Key
from pynput.mouse import Controller as Mouse

DIR = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(DIR, "config.json")
DEFAULT_PATH = os.path.join(DIR, "default_config.json")
PORT = 8765
URL = f"http://localhost:{PORT}"
VENDOR = 0x0B33
PRODUCTS = {0x0030: "ShuttlePRO V2", 0x0020: "ShuttleXpress", 0x0010: "ShuttlePRO (v1)"}
WIN, MAC = sys.platform.startswith("win"), sys.platform == "darwin"

kb, mouse = Controller(), Mouse()
ALIASES = {"cmd": Key.cmd, "ctrl": Key.ctrl, "opt": Key.alt, "alt": Key.alt, "option": Key.alt,
           "return": Key.enter, "esc": Key.esc}
WHEEL = {"wheelup": 1, "wheeldown": -1}

if not os.path.exists(CFG_PATH):
    shutil.copy(DEFAULT_PATH, CFG_PATH)
cfg = json.load(open(CFG_PATH))
cfg.setdefault("auto_switch", True)
if MAC and cfg["active_profile"] == "Riverside (Windows)" and "Riverside (Mac)" in cfg["profiles"]:
    cfg["active_profile"] = "Riverside (Mac)"
state = {"connected": False, "device": "", "buttons": [], "shuttle": 0, "jog": 0,
         "live": True, "last": "", "last_n": 0, "active": cfg["active_profile"],
         "window": "", "shift": False}
lock = threading.Lock()
tray = None

def save_cfg():
    json.dump(cfg, open(CFG_PATH, "w"), indent=1)

def prof():
    return cfg["profiles"].get(state["active"]) or next(iter(cfg["profiles"].values()))

def notify(msg):
    print(msg)
    try:
        if tray: tray.notify(msg, "ShuttlePRO")
    except Exception: pass

# ---------- sending keys ----------
def parse_key(t):
    if t in ALIASES: return ALIASES[t]
    if hasattr(Key, t): return getattr(Key, t)
    if len(t) == 1: return t
    raise ValueError(t)

def send_step(step):
    step = step.strip().lower()
    if not step: return
    if step.startswith("wait"):
        time.sleep(min(float(step[4:].strip() or 100), 5000) / 1000); return
    parts = [k.strip() for k in step.split("+")]
    wheel = WHEEL.get(parts[-1])
    ks = [parse_key(k) for k in (parts[:-1] if wheel else parts)]
    for k in ks: kb.press(k)
    if wheel: mouse.scroll(0, wheel)
    for k in reversed(ks): kb.release(k)

def run(action, label=""):
    """action: one shortcut ('ctrl+z') or a macro ('s > l > s > backspace', 'wait 200')."""
    if not action: return
    with lock:
        state["last"] = (label or action) + ("" if state["live"] else "  (test)")
        state["last_n"] += 1
    if not state["live"]: return
    try:
        for step in action.split(">"): send_step(step)
    except ValueError as e:
        print("Unknown key:", e)

# ---------- device ----------
class Shuttle:
    def __init__(s):
        s.pb, s.pj, s.level = 0, None, 0
        threading.Thread(target=s.repeat_loop, daemon=True).start()

    def filt(s, v):
        sh = prof()["shuttle"]
        if sh.get("ignore_right_end", True) and v == 7: return 0   # worn sensor flicker
        if abs(v) <= sh.get("deadzone", 0): return 0
        return v

    def handle(s, d):
        if len(d) < 5: return
        raw = d[0] - 256 if d[0] > 127 else d[0]
        jog, b = d[1], d[3] | (d[4] << 8)
        p = prof()
        shift_btn = p.get("shift_button") or ""
        shift_bit = (1 << (int(shift_btn) - 1)) if shift_btn else 0
        shifted = bool(b & shift_bit)
        state["shift"] = shifted
        ch = b ^ s.pb
        for i in range(16):
            bit = 1 << i
            if ch & b & bit and bit != shift_bit:
                n = str(i + 1)
                layer = "2" if shifted else ""
                run(p.get("buttons" + layer, {}).get(n, ""), p.get("labels" + layer, {}).get(n, "") or f"Button {n}")
        s.pb = b
        if s.pj is not None and jog != s.pj:
            dl = (jog - s.pj + 128) % 256 - 128
            side = "right" if dl > 0 else "left"
            j = p.get("jog2" if shifted and p.get("jog2") else "jog")
            for _ in range(abs(dl)): run(j[side], "Jog " + side)
            with lock: state["jog"] += dl
        s.pj = jog
        v = s.filt(raw)
        with lock:
            state["buttons"] = [i + 1 for i in range(16) if b & (1 << i)]
        if p["shuttle"].get("mode") == "speed": s.speed_mode(v)
        with lock: state["shuttle"] = v

    def speed_mode(s, v):
        """Press the side key once per notch (players that speed up on repeated J/L)."""
        sh = prof()["shuttle"]
        if v == state["shuttle"]: return
        old = state["shuttle"]
        if v == 0 or (old and (v > 0) != (old > 0)):
            run(sh.get("stop", "k"), "Shuttle stop"); old = 0
        if v:
            side = "right" if v > 0 else "left"
            for _ in range(max(0, abs(v) - abs(old))): run(sh[side], "Shuttle " + side)

    def repeat_loop(s):
        while True:
            pos = state["shuttle"]; sh = prof()["shuttle"]
            if pos == 0 or sh.get("mode") == "speed": time.sleep(0.02); continue
            side = "right" if pos > 0 else "left"
            run(sh[side], "Shuttle " + side)
            time.sleep(1.0 / sh["rates_hz"][min(abs(pos), 7) - 1])

def device_loop():
    while True:
        dev = None
        for d in hid.enumerate(VENDOR, 0):
            if d["product_id"] in PRODUCTS:
                try:
                    dev = hid.device(); dev.open_path(d["path"])
                    state["device"] = PRODUCTS[d["product_id"]]; break
                except OSError: dev = None
        if not dev:
            if state["connected"]: notify("ShuttlePRO disconnected")
            state["connected"] = False; refresh_tray(); time.sleep(2); continue
        state["connected"] = True; notify(f"{state['device']} connected"); refresh_tray()
        s = Shuttle()
        try:
            while True:
                d = dev.read(8, 500)
                if d: s.handle(d)
        except OSError:
            try: dev.close()
            except Exception: pass

# ---------- auto-switch profile by front window ----------
def front_window():
    try:
        if WIN:
            import ctypes
            u = ctypes.windll.user32
            h = u.GetForegroundWindow(); n = u.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, buf, n + 1)
            return buf.value
        if MAC:
            import Quartz
            ws = Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, 0)
            for w in ws:
                if w.get("kCGWindowLayer") == 0:
                    return f'{w.get("kCGWindowOwnerName", "")} {w.get("kCGWindowName", "") or ""}'.strip()
    except Exception:
        pass
    return ""

def auto_switch_loop():
    while True:
        time.sleep(0.5)
        title = front_window()
        if not title or "shuttlepro" in title.lower(): continue
        state["window"] = title
        if not cfg.get("auto_switch"): continue
        t = title.lower()
        plat = "win" if WIN else "mac" if MAC else "linux"
        for name, p in cfg["profiles"].items():
            if p.get("platform") not in (None, "", plat): continue
            if any(m.strip() and m.strip().lower() in t for m in p.get("match", [])):
                if name != state["active"]:
                    state["active"] = name; refresh_tray()
                break

# ---------- web settings page ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ctype="application/json", code=200):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/": self.send(open(os.path.join(DIR, "ui.html"), "rb").read(), "text/html; charset=utf-8")
        elif self.path == "/icon.png": self.send(open(os.path.join(DIR, "icon.png"), "rb").read(), "image/png")
        elif self.path == "/config": self.send(json.dumps(cfg))
        elif self.path == "/defaults": self.send(open(DEFAULT_PATH, "rb").read())
        elif self.path == "/state":
            with lock: self.send(json.dumps(state))
        else: self.send_error(404)
    def do_POST(self):
        if self.headers.get("Origin") not in (None, URL, f"http://127.0.0.1:{PORT}"):
            return self.send_error(403)
        n = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(n) or b"null")
        global cfg
        if self.path == "/config":
            cfg = data; state["active"] = cfg["active_profile"]; save_cfg(); refresh_tray(); self.send('{"ok":true}')
        elif self.path == "/live":
            state["live"] = bool(data); refresh_tray(); self.send('{"ok":true}')
        elif self.path == "/update":
            self.send(json.dumps(update()))
        elif self.path == "/quit":
            self.send('{"ok":true}'); threading.Timer(0.3, quit_app).start()
        else: self.send_error(404)

REPO_ZIP = "https://github.com/maximaker/shuttlepro-driver/archive/refs/heads/main.zip"

def update():
    """Download the latest version from GitHub, then restart."""
    import urllib.request, zipfile, io, hashlib
    try:
        if shutil.which("git") and os.path.isdir(os.path.join(DIR, ".git")):
            r = subprocess.run(["git", "-C", DIR, "pull", "--ff-only"], capture_output=True, text=True)
            out = (r.stdout + r.stderr).strip()
            if r.returncode: return {"ok": False, "msg": out}
            if "Already up to date" in out: return {"ok": True, "msg": "You have the latest version."}
        else:
            data = urllib.request.urlopen(REPO_ZIP, timeout=30).read()
            changed = False
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    rel = info.filename.split("/", 1)[1] if "/" in info.filename else ""
                    if not rel or info.is_dir() or rel == "config.json": continue
                    new = z.read(info); dest = os.path.join(DIR, rel)
                    old = open(dest, "rb").read() if os.path.exists(dest) else None
                    if old != new:
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        open(dest, "wb").write(new); changed = True
            if not changed: return {"ok": True, "msg": "You have the latest version."}
    except Exception as e:
        return {"ok": False, "msg": f"Update failed: {e}"}
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", os.path.join(DIR, "requirements.txt")])
    threading.Timer(0.5, restart).start()
    return {"ok": True, "msg": "Updated. Restarting…", "restart": True}

def restart():
    try:
        if tray: tray.stop()
    except Exception: pass
    subprocess.Popen([sys.executable, os.path.join(DIR, "shuttle.py"), "--no-browser"], cwd=DIR)
    os._exit(0)

def quit_app():
    try:
        if tray: tray.stop()
    except Exception: pass
    os._exit(0)

# ---------- tray icon ----------
def refresh_tray():
    try:
        if tray:
            tray.title = f"ShuttlePRO · {'connected' if state['connected'] else 'not connected'} · {state['active']}"
            tray.update_menu()
    except Exception: pass

def build_tray():
    import pystray
    from PIL import Image
    def set_profile(name):
        def f(icon, item):
            state["active"] = cfg["active_profile"] = name; save_cfg(); refresh_tray()
        return f
    def profiles_menu():
        return [pystray.MenuItem(n, set_profile(n), checked=lambda i, n=n: state["active"] == n, radio=True)
                for n in cfg["profiles"]]
    def toggle_live(icon, item): state["live"] = not state["live"]; refresh_tray()
    def toggle_auto(icon, item): cfg["auto_switch"] = not cfg.get("auto_switch"); save_cfg(); refresh_tray()
    menu = pystray.Menu(
        pystray.MenuItem(lambda i: ("● " if state["connected"] else "○ ") + (state["device"] or "ShuttlePRO") +
                         (" connected" if state["connected"] else " not connected"), None, enabled=False),
        pystray.MenuItem("Open settings", lambda i, it: webbrowser.open(URL), default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Profile", pystray.Menu(profiles_menu)),
        pystray.MenuItem("Switch profile by app", toggle_auto, checked=lambda i: cfg.get("auto_switch")),
        pystray.MenuItem("Test mode (send no keys)", toggle_live, checked=lambda i: not state["live"]),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", lambda i, it: quit_app()))
    return pystray.Icon("ShuttlePRO", Image.open(os.path.join(DIR, "icon.png")), "ShuttlePRO", menu)

# ---------- main ----------
def main():
    global tray
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        webbrowser.open(URL); return          # already running: just show the page
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=device_loop, daemon=True).start()
    threading.Thread(target=auto_switch_loop, daemon=True).start()
    if "--no-browser" not in sys.argv: webbrowser.open(URL)
    try:
        tray = build_tray()
    except Exception as e:
        print("Tray icon unavailable:", e); tray = None
    if tray:
        refresh_tray(); tray.run()            # blocks until Quit
    else:
        print("ShuttlePRO running:", URL, "(Ctrl+C to quit)")
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt: pass

if __name__ == "__main__":
    main()
