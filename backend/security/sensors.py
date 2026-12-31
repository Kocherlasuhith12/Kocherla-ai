"""What Windows itself says about programs on this computer: which one opened a connection to KOCHERLA,
and which ones use the camera or microphone. The same facts as Settings > Privacy & security shows; only
names of programs are read, never what they do with them."""
from __future__ import annotations

import os

SENSORS = {"webcam": "camera", "microphone": "microphone"}
STORE = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


def uses() -> list[dict]:
    """[{"sensor": "camera" | "microphone", "app", "now", "last"}] for every program that has used one."""
    if os.name != "nt":
        return []
    import winreg

    out: dict[tuple[str, str], dict] = {}

    def read(path: str, sensor: str) -> None:
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            return
        with key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                name = winreg.EnumKey(key, i)
                if name == "NonPackaged":
                    read(path + "\\" + name, sensor)
                    continue
                try:
                    with winreg.OpenKey(key, name) as k:
                        start = winreg.QueryValueEx(k, "LastUsedTimeStart")[0]
                        stop = winreg.QueryValueEx(k, "LastUsedTimeStop")[0]
                except OSError:
                    continue  # asked for permission, but never used it
                if not start:
                    continue
                app = app_name(name)
                last = max(start, stop) / 1e7 - 11644473600  # Windows counts from 1601
                old = out.get((sensor, app))
                out[(sensor, app)] = {"sensor": sensor, "app": app, "now": stop == 0 or bool(old and old["now"]),
                                      "last": max(last, old["last"] if old else 0)}

    for folder, sensor in SENSORS.items():
        read(f"{STORE}\\{folder}", sensor)
    return sorted(out.values(), key=lambda u: (not u["now"], -u["last"]))


def app_name(key: str) -> str:
    """"C:#Program Files#Zoom#zoom.exe" -> "zoom.exe"; "Microsoft.WindowsCamera_8wek..." -> "WindowsCamera"."""
    if "#" in key:
        return key.rsplit("#", 1)[1][:60]
    name = key.split("_", 1)[0]
    return name.rsplit(".", 1)[-1][:60] or name[:60]


def program_on_port(port: int) -> str:
    """The name of the program on this computer whose connection comes from this port, or ""."""
    import psutil

    try:
        for c in psutil.net_connections(kind="tcp"):
            if c.laddr and c.laddr.port == port and c.pid:
                return psutil.Process(c.pid).name()[:60]
    except (psutil.Error, OSError):
        pass
    return ""
