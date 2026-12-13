"""Auto-update for the Windows exe, from the GitHub releases of this project.

  check()    the latest release, if it's newer than this build (None otherwise)
  prepare()  download its RAMI-<tag>.zip, check it against the release's
             RAMI-<tag>.zip.sha256, unpack it, delete the zip, write the update script
  launch()   start that script; the caller then closes R.A.M.I.
  cli()      the same for the window:  rami-bot.exe update check | install  (JSON lines)

The script (a .bat in APP_DIR/_update) waits for R.A.M.I. to close, replaces the program files
(RAMI.exe, rami-bot.exe, _internal/, tesseract/, README.txt, stop.bat) and keeps config/,
logs/ and unknown/. It then reopens R.A.M.I. and deletes _update, itself included.

Moving from MLGG (v1.0.9 and older): those versions only look for MLGG-windows.zip with
MLGG.exe inside, so the release workflow also uploads a "bridge" MLGG-windows.zip: this same
build plus MLGG.exe / mlgg-bot.exe (copies of RAMI.exe / rami-bot.exe). The old updater
installs it and starts MLGG.exe; that copy starts RAMI.exe and quits, and RAMI.exe deletes
the two old names (the window does this, in app/src-tauri).
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

from pathlib import Path

from .paths import APP_DIR, FROZEN
from .version import VERSION

DEFAULT_REPO = "mraflya1204/RAMI"  # was GirlsGardenMazeScript (GitHub redirects the old name)
GUI_EXE, BOT_EXE = "RAMI.exe", "rami-bot.exe"
LEGACY_EXES = ("MLGG.exe", "mlgg-bot.exe")  # names before the rename to R.A.M.I.
UPDATE_DIR = APP_DIR / "_update"
TIMEOUT = 20
API = "https://api.github.com/repos/{repo}/releases/latest"
HEADERS = {"User-Agent": "RAMI-updater", "Accept": "application/vnd.github+json"}


def parse(tag):
    """'v1.2.3' -> (1, 2, 3); None if it isn't a version number."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", str(tag).strip())
    return tuple(int(p) for p in m.group(1).split(".")) if m else None


def is_newer(tag, current=VERSION):
    new, cur = parse(tag), parse(current)
    if new is None:
        return False
    return cur is None or new > cur  # a "dev" build updates to any release


def _get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def check(repo=DEFAULT_REPO):
    """{'tag', 'zip_url', 'sha_url', 'size'} of the latest release if it's newer, else None."""
    data = json.loads(_get(API.format(repo=repo)))
    tag = data.get("tag_name", "")
    assets = {a["name"]: a for a in data.get("assets", [])}
    name = asset_name(tag)
    if not is_newer(tag) or name not in assets or name + ".sha256" not in assets:
        return None
    return {"tag": tag, "zip_url": assets[name]["browser_download_url"],
            "sha_url": assets[name + ".sha256"]["browser_download_url"],
            "size": assets[name].get("size", 0)}


def asset_name(tag):
    """The release's zip: RAMI-v1.1.0.zip"""
    return f"RAMI-{tag}.zip"


def prepare(release, progress=lambda done, total: None):
    """Download, verify and unpack the update into _update/new. Returns that folder."""
    shutil.rmtree(UPDATE_DIR, ignore_errors=True)
    UPDATE_DIR.mkdir(parents=True)
    zip_path = UPDATE_DIR / "update.zip"
    want = _get(release["sha_url"]).decode("ascii", "replace").split()[0].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", want):
        raise RuntimeError("the release's checksum file is not valid")
    sha = hashlib.sha256()
    req = urllib.request.Request(release["zip_url"], headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r, open(zip_path, "wb") as f:
        total = int(r.headers.get("Content-Length") or release.get("size") or 0)
        done = 0
        while chunk := r.read(1 << 16):
            f.write(chunk)
            sha.update(chunk)
            done += len(chunk)
            progress(done, total)
    if sha.hexdigest() != want:
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        raise RuntimeError("the download doesn't match the release's checksum, so it wasn't installed")
    new = UPDATE_DIR / "new"
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():  # never write outside the update folder
            target = (new / name).resolve()
            if new.resolve() not in target.parents and target != new.resolve():
                raise RuntimeError(f"unsafe path in the update: {name}")
        z.extractall(new)
    zip_path.unlink()  # the zip isn't needed once unpacked
    root = new / "RAMI" if (new / "RAMI").is_dir() else new  # the zip holds a RAMI\ folder
    if not (root / GUI_EXE).exists() or not (root / BOT_EXE).exists():
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        raise RuntimeError(f"the update doesn't contain {GUI_EXE} and {BOT_EXE}")
    write_script(root)
    return root


def write_script(new_root):
    """The .bat that swaps the files once R.A.M.I. has closed (a running exe can't be replaced)."""
    app, upd = str(APP_DIR), str(UPDATE_DIR)
    lines = [
        "@echo off",
        "chcp 65001 >nul",  # the paths are written as UTF-8
        "title Updating R.A.M.I.",
        f'set "APP={app}"',
        f'set "NEW={new_root}"',
        f'set "UPD={upd}"',
        'cd /d "%APP%"',  # not inside _update: a folder in use can't be deleted at the end
        "echo Updating R.A.M.I. - please wait, don't close this window.",
        # keep the old exes: if one can't be replaced, they're put back and nothing changes
        'mkdir "%UPD%\\old" 2>nul',
        'copy /y "%APP%\\RAMI.exe" "%UPD%\\old\\" >nul 2>nul',
        'copy /y "%APP%\\rami-bot.exe" "%UPD%\\old\\" >nul 2>nul',
        "set /a tries=0",
        ":wait",  # until R.A.M.I. and the bot have closed (a running exe can't be deleted)
        'del /f /q "%APP%\\RAMI.exe" 2>nul',
        'del /f /q "%APP%\\rami-bot.exe" 2>nul',
        'if not exist "%APP%\\RAMI.exe" if not exist "%APP%\\rami-bot.exe" goto swap',
        "set /a tries+=1",
        "if %tries% geq 60 goto restore",
        "ping -n 2 127.0.0.1 >nul",
        "goto wait",
        ":restore",
        'if not exist "%APP%\\RAMI.exe" copy /y "%UPD%\\old\\RAMI.exe" "%APP%\\" >nul',
        'if not exist "%APP%\\rami-bot.exe" copy /y "%UPD%\\old\\rami-bot.exe" "%APP%\\" >nul',
        "echo.",
        "echo R.A.M.I. or the bot is still running, so the update was not installed.",
        "echo Close every R.A.M.I. window and click Update again. Nothing was changed.",
        'rmdir /s /q "%UPD%\\new" 2>nul',
        "pause",
        "exit /b 1",
        ":swap",
        'if exist "%APP%\\_internal" rmdir /s /q "%APP%\\_internal"',
        'if exist "%NEW%\\tesseract" if exist "%APP%\\tesseract" rmdir /s /q "%APP%\\tesseract"',
        # config\ is never copied over: the user's settings stay (new defaults ship inside _internal)
        'if exist "%NEW%\\config" rmdir /s /q "%NEW%\\config"',
        'xcopy /e /i /q /y "%NEW%" "%APP%" >nul || goto failed',
        # the names from before the rename (a bridge update leaves them behind)
        *[f'del /f /q "%APP%\\{n}" 2>nul' for n in LEGACY_EXES],
        'start "" "%APP%\\RAMI.exe"',
        '(goto) 2>nul & rmdir /s /q "%UPD%"',  # delete the update folder, this script included
        ":failed",
        "echo.",
        "echo The update could not be copied into place.",
        "echo The new version is in %NEW% - copy its contents into %APP% by hand.",
        "pause",
    ]
    (UPDATE_DIR / "apply_update.bat").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


def launch():
    """Start the update script in its own console window. The caller must then exit."""
    script = UPDATE_DIR / "apply_update.bat"
    subprocess.Popen(["cmd", "/c", str(script)], cwd=str(APP_DIR),
                     creationflags=0x00000010 | 0x00000200)  # new console, new process group


def clean_leftovers():
    """Remove what a failed or interrupted update left behind (R.A.M.I. isn't updating now)."""
    shutil.rmtree(UPDATE_DIR, ignore_errors=True)


def available():
    """Updating only makes sense for the Windows exe."""
    return FROZEN


def cli(args):
    """For the window. Prints JSON, one object per line; returns the exit code.
      update check     the newer release ({"tag", ...}) or null; also clears update leftovers
      update install   download and unpack it ({"progress": done, "total": n} lines), start
                       the swap script and print {"ok": true}: the window must close now
    """
    def out(obj):
        print(json.dumps(obj), flush=True)
    try:
        if args == ["check"]:
            clean_leftovers()
            out(check() if available() else None)
        elif args == ["install"]:
            if not available():
                raise RuntimeError("only the Windows version updates itself")
            release = check()
            if not release:
                raise RuntimeError("there is no newer version")
            last = [0.0]
            def progress(done, total):
                if time.monotonic() - last[0] > .25 or done == total:
                    last[0] = time.monotonic()
                    out({"progress": done, "total": total})
            prepare(release, progress)
            launch()
            out({"ok": True, "tag": release["tag"]})
        else:
            raise RuntimeError("usage: update check | update install")
        return 0
    except Exception as err:  # noqa: BLE001  (shown in the window as it is)
        out({"error": str(err) or type(err).__name__})
        return 1
