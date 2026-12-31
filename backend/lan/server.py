"""The home-network (iPad / phone) listener.

Off by default. When the owner turns it on in Settings, a second HTTPS server
starts inside the backend process, on the same event loop as the localhost
one, serving the same app behind LanGuard. Turning it off stops it at once.
The localhost listener on 127.0.0.1:8765 is never changed by this.
"""
from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import logging
import os
import socket
from pathlib import Path

import psutil
import uvicorn

from . import certs
from .guard import LanGuard
from .pairing import Pairing

log = logging.getLogger("kocherla")
VIRTUAL = ("vethernet", "virtualbox", "vmware", "hyper-v", "loopback", "bluetooth", "tailscale", "zerotier", "wsl")


def is_private(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and any(a in n for n in certs.PRIVATE_NETS) and not a.is_link_local


def route_ip() -> str | None:
    """The address this PC uses towards the home router. A UDP "connect" sends no packet;
    it only asks Windows which local address it would use."""
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        return ip if is_private(ip) else None
    return None


def local_ips() -> list[str]:
    """This PC's private IPv4 addresses on network adapters that are up, the router-facing one first."""
    stats = psutil.net_if_stats()
    found: list[str] = []
    for name, addrs in psutil.net_if_addrs().items():
        if not stats.get(name) or not stats[name].isup or name.lower().startswith(VIRTUAL):
            continue
        for a in addrs:
            if a.family == socket.AF_INET and is_private(a.address):
                found.append(a.address)
    best = route_ip()
    if best:
        found = [best] + [i for i in found if i != best]
    return list(dict.fromkeys(found))


def host_names() -> list[str]:
    h = socket.gethostname().lower()
    return [f"{h}.local"] if h else []


class _Server(uvicorn.Server):
    """A uvicorn server that leaves Ctrl+C handling to the main server."""

    @contextlib.contextmanager
    def capture_signals(self):
        yield


class LanServer:
    def __init__(self, app, store, cert_dir: Path, port: int, bind_host: str = "0.0.0.0", center=None) -> None:
        self.inner = app
        self.store = store
        self.cert_dir = cert_dir
        self.port = port
        self.bind_host = bind_host  # tests use 127.0.0.1
        self.center = center  # SecurityCenter: refused requests, open connections, the paired devices
        self.pairing = center.pairing if center is not None else Pairing(store)
        self._server: _Server | None = None
        self._task: asyncio.Task | None = None
        self._sock: socket.socket | None = None
        self.ips: list[str] = []
        self.error: str | None = None
        self._hosts: set[str] = set()

    def _ips(self) -> list[str]:
        return local_ips()

    # -- state ------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def hosts(self) -> set[str]:
        return self._hosts

    def url(self) -> str | None:
        return f"https://{self.ips[0]}:{self.port}" if self.ips else None

    def status(self) -> dict:
        now_ips = self._ips()
        return {
            "enabled": bool(self.store.get_setting("lan_enabled", False)),
            "running": self.running,
            "port": self.port,
            "url": self.url() if self.running else None,
            "addresses": self.ips if self.running else now_ips,
            # The router gave the PC a new address since sharing started: restart to follow it.
            "address_changed": self.running and bool(now_ips) and now_ips[0] not in self.ips,
            "error": self.error,
            "devices": self.pairing.devices(),
            "ca_fingerprint": certs.ca_fingerprint(self.cert_dir) if (self.cert_dir / "ca.pem").exists() else None,
        }

    # -- start / stop -------------------------------------------------------------
    async def start(self) -> bool:
        if self.running:
            return True
        self.error = None
        if os.environ.get("PYTEST_CURRENT_TEST") and self.bind_host != "127.0.0.1":
            raise RuntimeError("tests must not open a port on the home network")
        ips = self._ips()
        if not ips:
            self.error = "no_network"
            return False
        names = host_names()
        try:
            certfile, keyfile = await asyncio.to_thread(certs.ensure_server_cert, self.cert_dir, ips, names)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if hasattr(socket, "SO_EXCLUSIVEADDRUSE")
                            else socket.SO_REUSEADDR, 1)
            sock.bind((self.bind_host, self.port))
            sock.listen(64)
            sock.setblocking(False)
        except OSError as e:
            self.error = "port_busy" if getattr(e, "winerror", None) in (10048, 10013) else f"start_failed: {e}"
            return False
        self.ips = ips
        self._hosts = set(ips) | set(names)
        app = LanGuard(self.inner, self.pairing, self.hosts, self.port, self.center)
        config = uvicorn.Config(app, ssl_certfile=str(certfile), ssl_keyfile=str(keyfile), lifespan="off",
                                log_level="warning", ws_max_size=2**20, timeout_graceful_shutdown=3,
                                proxy_headers=False, server_header=False)
        self._sock = sock
        self._server = _Server(config)
        self._task = asyncio.create_task(self._server.serve(sockets=[sock]))
        for _ in range(100):
            if self._server.started or self._task.done():
                break
            await asyncio.sleep(0.05)
        if not self._server.started:
            self.error = "start_failed"
            await self.stop()
            return False
        log.info("home-network sharing on at %s", self.url())
        return True

    async def follow_network(self) -> str | None:
        """Keep sharing on the PC's current address (called every few seconds while it is turned on).

        A phone hotspot or a router can give the PC a new address, or the network can come back after
        it was gone. Then sharing restarts on the new address (with a certificate for it), and the
        Companion app finds the PC again by itself. Returns what was done, or None.
        """
        if not self.store.get_setting("lan_enabled", False):
            return None
        ips = self._ips()
        if not ips:
            return None
        if self.running:
            if ips[0] in self.ips:
                return None
            old = self.ips[0] if self.ips else "?"
            await self.stop()
            ok = await self.start()
            log.info("PC address changed %s -> %s; sharing restarted: %s", old, ips[0], ok)
            return "restarted" if ok else "restart_failed"
        if self.error in (None, "no_network"):  # a network is back; a busy port is left to the user
            ok = await self.start()
            if ok:
                log.info("network available; sharing started at %s", self.url())
            return "started" if ok else None
        return None

    async def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._task is not None:
            try:
                await asyncio.wait_for(asyncio.shield(self._task), 6)
            except (asyncio.TimeoutError, Exception):  # noqa: BLE001
                if self._server is not None:
                    self._server.force_exit = True
                with contextlib.suppress(BaseException):
                    await asyncio.wait_for(self._task, 3)
        if self._sock is not None:
            with contextlib.suppress(OSError):
                self._sock.close()
        self._server = self._task = self._sock = None
        self._hosts = set()
