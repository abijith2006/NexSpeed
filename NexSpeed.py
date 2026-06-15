"""
NetPulse – Python Network Analyzer
No external packages required — uses only Python standard library.
Compatible with Python 3.6+
"""

import tkinter as tk
from tkinter import ttk
import threading
import urllib.request
import urllib.error
import time
import socket
import subprocess
import platform


# ── Speed test helpers (stdlib only) ──────────────────────────────────────────

def measure_download_speed() -> float:
    """Download a ~10 MB test file and return speed in Mbps."""
    # Public CDN files that are stable for speed testing
    test_urls = [
        "http://speedtest.tele2.net/10MB.zip",
        "http://ipv4.download.thinkbroadband.com/10MB.zip",
        "https://releases.ubuntu.com/focal/ubuntu-20.04.6-desktop-amd64.iso",
    ]
    chunk_size = 65536  # 64 KB
    measure_bytes = 5 * 1024 * 1024  # Stop after 5 MB for speed

    for url in test_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NetPulse/1.0"})
            start = time.perf_counter()
            total = 0
            with urllib.request.urlopen(req, timeout=15) as resp:
                while total < measure_bytes:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    total += len(chunk)
            elapsed = time.perf_counter() - start
            if elapsed > 0 and total > 0:
                return (total * 8) / (elapsed * 1_000_000)  # Mbps
        except Exception:
            continue
    raise RuntimeError("All download test servers unreachable.")


def measure_upload_speed() -> float:
    """Upload ~2 MB of data to httpbin and return speed in Mbps."""
    upload_urls = [
        "https://httpbin.org/post",
        "https://httpbun.com/post",
    ]
    data_size = 2 * 1024 * 1024  # 2 MB
    payload = b"x" * data_size

    for url in upload_urls:
        try:
            req = urllib.request.Request(
                url,
                data=payload,
                method="POST",
                headers={
                    "Content-Type": "application/octet-stream",
                    "User-Agent": "NetPulse/1.0",
                },
            )
            start = time.perf_counter()
            with urllib.request.urlopen(req, timeout=20):
                pass
            elapsed = time.perf_counter() - start
            if elapsed > 0:
                return (data_size * 8) / (elapsed * 1_000_000)
        except Exception:
            continue
    raise RuntimeError("All upload test servers unreachable.")


def measure_ping(host: str = "8.8.8.8") -> float:
    """Return round-trip latency to host in milliseconds."""
    system = platform.system().lower()
    flag = "-n" if system == "windows" else "-c"
    try:
        out = subprocess.check_output(
            ["ping", flag, "3", host],
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).decode(errors="ignore")
        # Parse "time=XX ms" or "avg = XX"
        for line in out.splitlines():
            line_l = line.lower()
            if "avg" in line_l or "average" in line_l:
                parts = line.replace("=", "/").split("/")
                for p in parts:
                    p = p.strip().rstrip(" ms")
                    try:
                        return float(p)
                    except ValueError:
                        continue
        # Fallback: grab first "time=" value
        import re
        m = re.search(r"time[=<](\d+\.?\d*)", out)
        if m:
            return float(m.group(1))
    except Exception:
        pass
    # Socket-level fallback
    try:
        start = time.perf_counter()
        s = socket.create_connection((host, 53), timeout=3)
        s.close()
        return (time.perf_counter() - start) * 1000
    except Exception:
        return -1.0


def get_wifi_name() -> str:
    """Return connected Wi-Fi SSID (best-effort, cross-platform)."""
    system = platform.system().lower()
    try:
        if system == "windows":
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"], timeout=5
            ).decode(errors="ignore")
            for line in out.splitlines():
                if "SSID" in line and "BSSID" not in line:
                    return line.split(":", 1)[1].strip()
        elif system == "darwin":
            out = subprocess.check_output(
                ["/System/Library/PrivateFrameworks/Apple80211.framework"
                 "/Versions/Current/Resources/airport", "-I"],
                timeout=5,
            ).decode(errors="ignore")
            for line in out.splitlines():
                if " SSID:" in line:
                    return line.split(":", 1)[1].strip()
        else:  # Linux
            for cmd in [
                ["iwgetid", "-r"],
                ["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"],
            ]:
                try:
                    out = subprocess.check_output(cmd, timeout=5).decode(errors="ignore").strip()
                    if out:
                        # nmcli gives "yes:SSID"
                        if ":" in out:
                            for line in out.splitlines():
                                if line.startswith("yes:"):
                                    return line.split(":", 1)[1]
                        return out.splitlines()[0]
                except Exception:
                    continue
    except Exception:
        pass
    return "Connected Network"


# ── GUI ───────────────────────────────────────────────────────────────────────

class NetPulse:
    # Palette
    BG         = "#0f172a"   # deep navy
    CARD       = "#1e293b"   # slate card
    ACCENT     = "#38bdf8"   # sky blue
    GREEN      = "#4ade80"   # download
    PURPLE     = "#c084fc"   # upload
    ORANGE     = "#fb923c"   # ping
    TEXT       = "#f1f5f9"
    SUBTEXT    = "#94a3b8"
    BTN        = "#0ea5e9"
    BTN_HOVER  = "#0284c7"

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("NexSpeed")
        self.root.geometry("480x560")
        self.root.resizable(False, False)
        self.root.configure(bg=self.BG)
        self._center_window()
        self._show_splash()

    def _center_window(self):
        self.root.update_idletasks()
        w, h = 480, 560
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    # ── Splash ──────────────────────────────────────────────────────────────

    def _show_splash(self):
        self.splash = tk.Frame(self.root, bg=self.BG)
        self.splash.place(relwidth=1, relheight=1)

        tk.Label(
            self.splash, text="NexSpeed",
            font=("Segoe UI", 42, "bold"),
            fg=self.ACCENT, bg=self.BG,
        ).pack(expand=True, pady=(120, 4))

        tk.Label(
            self.splash, text="Network Speed Analyzer",
            font=("Segoe UI", 13),
            fg=self.SUBTEXT, bg=self.BG,
        ).pack()

        # Animated dots
        self._dot_label = tk.Label(
            self.splash, text="●  ●  ●",
            font=("Segoe UI", 16),
            fg=self.ACCENT, bg=self.BG,
        )
        self._dot_label.pack(pady=40)
        self._animate_dots(0)

        self.root.after(2800, self._launch_main)

    def _animate_dots(self, frame):
        frames = ["●  ○  ○", "○  ●  ○", "○  ○  ●", "○  ●  ○"]
        try:
            self._dot_label.config(text=frames[frame % 4])
            self.root.after(300, lambda: self._animate_dots(frame + 1))
        except tk.TclError:
            pass  # widget destroyed

    # ── Main UI ─────────────────────────────────────────────────────────────

    def _launch_main(self):
        self.splash.destroy()
        self._build_ui()
        self._start_test()

    def _build_ui(self):
        self.root.configure(bg=self.BG)

        # Header
        hdr = tk.Frame(self.root, bg=self.BG)
        hdr.pack(fill="x", padx=24, pady=(20, 4))
        tk.Label(hdr, text="NexSpeed", font=("Segoe UI", 22, "bold"),
                 fg=self.ACCENT, bg=self.BG).pack(side="left")
        self.wifi_lbl = tk.Label(hdr, text="📶  Detecting…",
                                  font=("Segoe UI", 10), fg=self.SUBTEXT, bg=self.BG)
        self.wifi_lbl.pack(side="right", pady=8)

        # Divider
        tk.Frame(self.root, bg=self.CARD, height=1).pack(fill="x", padx=24, pady=4)

        # Stat cards row
        cards_frame = tk.Frame(self.root, bg=self.BG)
        cards_frame.pack(fill="x", padx=24, pady=16)

        self.dl_val, self.dl_card = self._stat_card(cards_frame, "⬇  Download", self.GREEN, 0)
        self.ul_val, self.ul_card = self._stat_card(cards_frame, "⬆  Upload",   self.PURPLE, 1)
        self.pg_val, self.pg_card = self._stat_card(cards_frame, "⚡  Ping",     self.ORANGE, 2)

        cards_frame.columnconfigure(0, weight=1)
        cards_frame.columnconfigure(1, weight=1)
        cards_frame.columnconfigure(2, weight=1)

        # Progress bar
        prog_frame = tk.Frame(self.root, bg=self.BG)
        prog_frame.pack(fill="x", padx=24, pady=(4, 0))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("NP.Horizontal.TProgressbar",
                        troughcolor=self.CARD,
                        background=self.ACCENT,
                        bordercolor=self.BG,
                        lightcolor=self.ACCENT,
                        darkcolor=self.ACCENT)
        self.progress = ttk.Progressbar(
            prog_frame, style="NP.Horizontal.TProgressbar",
            mode="indeterminate", length=432)
        self.progress.pack(fill="x")

        # Status
        self.status_lbl = tk.Label(
            self.root, text="Starting speed test…",
            font=("Segoe UI", 10), fg=self.SUBTEXT, bg=self.BG)
        self.status_lbl.pack(pady=(10, 6))

        # Log box
        log_frame = tk.Frame(self.root, bg=self.CARD, bd=0)
        log_frame.pack(fill="both", expand=True, padx=24, pady=(0, 10))

        self.log = tk.Text(
            log_frame, bg=self.CARD, fg=self.SUBTEXT,
            font=("Consolas", 9), bd=0, relief="flat",
            state="disabled", wrap="word", height=7,
            insertbackground=self.ACCENT,
        )
        self.log.pack(fill="both", expand=True, padx=10, pady=8)

        # Button
        self.btn = tk.Button(
            self.root, text="▶  Run Test Again",
            font=("Segoe UI", 11, "bold"),
            bg=self.BTN, fg="white",
            activebackground=self.BTN_HOVER, activeforeground="white",
            bd=0, relief="flat", cursor="hand2",
            padx=24, pady=10,
            command=self._start_test,
        )
        self.btn.pack(pady=(0, 20))
        self.btn.bind("<Enter>", lambda e: self.btn.config(bg=self.BTN_HOVER))
        self.btn.bind("<Leave>", lambda e: self.btn.config(bg=self.BTN))

    def _stat_card(self, parent, label, color, col):
        card = tk.Frame(parent, bg=self.CARD, padx=10, pady=14)
        card.grid(row=0, column=col, padx=5, sticky="nsew")
        tk.Label(card, text=label, font=("Segoe UI", 9),
                 fg=self.SUBTEXT, bg=self.CARD).pack()
        val = tk.Label(card, text="--", font=("Segoe UI", 20, "bold"),
                       fg=color, bg=self.CARD)
        val.pack(pady=(4, 0))
        tk.Label(card, text="Mbps" if "Ping" not in label else "ms",
                 font=("Segoe UI", 8), fg=self.SUBTEXT, bg=self.CARD).pack()
        return val, card

    # ── Test logic ───────────────────────────────────────────────────────────

    def _log(self, msg: str):
        self.log.config(state="normal")
        self.log.insert("end", f"  {msg}\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def _clear_log(self):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")

    def _set_status(self, msg):
        self.root.after(0, lambda: self.status_lbl.config(text=msg))

    def _start_test(self):
        self.btn.config(state="disabled")
        self.progress.start(12)
        self._clear_log()
        # Reset values
        for lbl in (self.dl_val, self.ul_val, self.pg_val):
            lbl.config(text="--")
        self.root.after(0, lambda: self.wifi_lbl.config(text="📶  Detecting…"))
        self._set_status("Running speed test…")
        t = threading.Thread(target=self._run_test, daemon=True)
        t.start()

    def _run_test(self):
        def ui(fn): self.root.after(0, fn)

        # Wi-Fi
        self._log("🔍  Detecting network…")
        wifi = get_wifi_name()
        ui(lambda: self.wifi_lbl.config(text=f"📶  {wifi}"))
        self._log(f"✅  Network: {wifi}")

        # Ping
        self._log("⚡  Measuring latency…")
        ping = measure_ping()
        if ping > 0:
            ui(lambda: self.pg_val.config(text=f"{ping:.0f}"))
            self._log(f"✅  Ping: {ping:.1f} ms")
        else:
            ui(lambda: self.pg_val.config(text="N/A"))
            self._log("⚠️  Ping unavailable")

        # Download
        self._log("⬇  Measuring download speed…")
        self._set_status("Testing download speed…")
        try:
            dl = measure_download_speed()
            ui(lambda: self.dl_val.config(text=f"{dl:.1f}"))
            self._log(f"✅  Download: {dl:.2f} Mbps")
        except Exception as e:
            ui(lambda: self.dl_val.config(text="ERR"))
            self._log(f"❌  Download failed: {e}")

        # Upload
        self._log("⬆  Measuring upload speed…")
        self._set_status("Testing upload speed…")
        try:
            ul = measure_upload_speed()
            ui(lambda: self.ul_val.config(text=f"{ul:.1f}"))
            self._log(f"✅  Upload: {ul:.2f} Mbps")
        except Exception as e:
            ui(lambda: self.ul_val.config(text="ERR"))
            self._log(f"❌  Upload failed: {e}")

        self._log("🏁  Test complete!")
        self._set_status("Test complete ✓")
        ui(lambda: self.progress.stop())
        ui(lambda: self.btn.config(state="normal"))

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = NetPulse()
    app.run()
