"""Background mode on Linux: the game runs inside gamescope (Heroic: Settings → Gamescope).

Gamescope gives the game its own X server (Xwayland :1, :2 …) and draws it itself. That makes a
true background mode possible:
  - presses go into gamescope's own X server with XTest: your desktop's mouse pointer, keyboard
    focus and windows aren't touched, and the gamescope window may be covered or minimised;
  - the picture comes from gamescope's PipeWire video stream (inside gamescope the game's X
    window reads as black, because gamescope draws it with Vulkan).
"""
import glob
import json
import os
import subprocess
import threading
import time

import numpy as np

REF_W, REF_H = 1920, 1002


class GamescopeError(RuntimeError):
    pass


def x_displays():
    """Every local X display, e.g. [":0", ":1", ":2"]."""
    return sorted((":" + os.path.basename(p)[1:] for p in glob.glob("/tmp/.X11-unix/X*")),
                  key=lambda d: int(d[1:]) if d[1:].isdigit() else 999)


def is_gamescope_display(disp: str) -> bool:
    """Is `disp` the Xwayland of a gamescope (started with -noTouchPointerEmulation and no -auth,
    unlike the desktop's own Xwayland)? Checked on the Xwayland process' command line."""
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                args = f.read().split(b"\0")
        except OSError:
            continue
        if args and os.path.basename(args[0]) == b"Xwayland" and disp.encode() in args[1:2]:
            return b"-noTouchPointerEmulation" in args or b"-force-xrandr-emulation" in args
    return False


def _parents(pid: int):
    while pid > 1:
        yield pid
        try:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            return


def find_stream(game_pid=None) -> int:
    """The object.serial of gamescope's PipeWire video node (the one that runs the game when
    there are several gamescopes)."""
    try:
        objs = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=10).stdout)
    except Exception as err:
        raise GamescopeError(f"can't list PipeWire streams (pw-dump: {err})")
    clients = {o["id"]: ((o.get("info") or {}).get("props") or {}) for o in objs
               if o.get("type", "").endswith(":Client")}
    nodes = []
    for o in objs:
        p = (o.get("info") or {}).get("props") or {}
        if p.get("node.name") == "gamescope" and p.get("media.class") == "Video/Source":
            cp = clients.get(p.get("client.id"), {})
            nodes.append((p.get("object.serial"), cp.get("application.process.id")))
    if not nodes:
        raise GamescopeError("gamescope's video stream isn't there (gamescope built without PipeWire?)")
    if len(nodes) > 1 and game_pid:
        ancestors = set(_parents(int(game_pid)))
        for serial, pid in nodes:
            if pid and int(pid) in ancestors:
                return int(serial)
    return int(nodes[0][0])


class FrameStream:
    """Keeps the latest frame of gamescope's video, scaled to reference space (BGR)."""

    def __init__(self, serial: int):
        self.serial = serial
        self.frame = None
        self.at = 0.0
        self.proc = None
        self.error = None
        self._lock = threading.Lock()

    def start(self):
        size = REF_W * REF_H * 3
        cmd = ["gst-launch-1.0", "-q", "pipewiresrc", f"target-object={self.serial}", "always-copy=true",
               # a few frames a second is plenty for the bot, and spares the CPU
               "!", "videorate", "drop-only=true", "max-rate=4", "!", "videoconvert", "!", "videoscale", "!",
               f"video/x-raw,format=BGR,width={REF_W},height={REF_H}", "!", "fdsink", "fd=1", "sync=false"]
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        except FileNotFoundError:
            raise GamescopeError("gst-launch-1.0 is missing (install gstreamer and gst-plugin-pipewire)")

        def read():
            out = self.proc.stdout
            while True:
                buf = bytearray(size)
                view, got = memoryview(buf), 0
                while got < size:
                    n = out.readinto(view[got:])
                    if not n:
                        self.error = (self.proc.stderr.read() or b"").decode(errors="replace").strip()
                        return
                    got += n
                img = np.frombuffer(buf, np.uint8).reshape(REF_H, REF_W, 3)
                with self._lock:
                    self.frame, self.at = img, time.time()

        threading.Thread(target=read, daemon=True).start()
        deadline = time.time() + 10
        while self.frame is None and time.time() < deadline:
            if self.proc.poll() is not None:
                time.sleep(0.2)
                raise GamescopeError(f"gamescope's video stream didn't start ({self.error or 'no frames'})")
            time.sleep(0.05)
        if self.frame is None:
            self.stop()
            raise GamescopeError("no picture from gamescope's video stream")

    def latest(self, newer_than: float = 0.0, wait: float = 0.5):
        """The newest frame; waits up to `wait` s for one newer than `newer_than` (gamescope only
        sends frames when the picture changes, so an older one is still right)."""
        end = time.time() + wait
        while self.at <= newer_than and time.time() < end:
            time.sleep(0.02)
        if self.proc and self.proc.poll() is not None:
            raise GamescopeError(f"gamescope's video stream ended ({self.error or 'game closed?'})")
        with self._lock:
            return self.frame.copy()

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
