"""Home-network sharing (iPad / phone): settings for the PC, and the pages a device sees.

/api/lan/*  - for the PC only (LanGuard refuses it from the network).
/lan/*      - served only on the home-network listener: the pairing page, the
              welcome page and the certificate download.
"""
from __future__ import annotations

import html

import segno
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel

from ..lan import certs
from ..lan.guard import COOKIE

router = APIRouter(prefix="/api/lan", tags=["home network"])
pages = APIRouter(include_in_schema=False)
COOKIE_AGE = 365 * 24 * 3600


def _lan(request: Request):
    lan = getattr(request.app.state, "lan", None)
    if lan is None:
        raise HTTPException(503, "home-network sharing is not available")
    return lan


def _audit(request: Request, action: str, args: dict, result: str) -> None:
    request.app.state.services.store.audit(action, args, "ok", result, True, "settings")


class Enabled(BaseModel):
    enabled: bool


@router.get("/status")
async def status(request: Request):
    return _lan(request).status()


@router.put("/enabled")
async def set_enabled(body: Enabled, request: Request):
    lan = _lan(request)
    lan.store.set_setting("lan_enabled", body.enabled)
    if body.enabled:
        ok = await lan.start()
        _audit(request, "lan_sharing", {"enabled": True}, f"on at {lan.url()}" if ok else f"failed: {lan.error}")
    else:
        await lan.stop()
        lan.pairing.cancel_code()
        _audit(request, "lan_sharing", {"enabled": False}, "off")
    return lan.status()


@router.post("/restart")
async def restart(request: Request):
    lan = _lan(request)
    await lan.stop()
    if lan.store.get_setting("lan_enabled", False):
        await lan.start()
    return lan.status()


@router.post("/pair")
async def pair_code(request: Request, kind: str = "browser"):
    """A one-time pairing QR code: for a browser (iPad, phone browser) or, with kind=app, for the
    KOCHERLA Companion Android app, whose link also carries the home certificate's SHA-256 to pin."""
    lan = _lan(request)
    if not lan.running:
        raise HTTPException(409, "Turn on iPad & phone access first.")
    c = lan.pairing.new_code()
    if kind == "app":
        ip = lan.ips[0]
        url = (f"kocherla://pair?h={ip}&p={lan.port}&c={c['code']}"
               f"&f={certs.ca_sha256(lan.cert_dir)}")
    else:
        url = f"{lan.url()}/lan/pair?code={c['code']}"
    qr = segno.make(url, error="m").svg_data_uri(scale=6, border=2, dark="#000", light="#fff")
    return {"url": url, "qr": qr, "expires_in": c["expires_in"]}


@router.delete("/devices/{dev_id}")
async def remove_device(dev_id: str, request: Request):
    lan = _lan(request)
    gone = request.app.state.services.security.remove(dev_id)
    if not gone:
        raise HTTPException(404, "No such device.")
    _audit(request, "lan_device_removed", {"device": gone["name"]}, "removed")
    return lan.status()


# -- pages on the home-network listener ----------------------------------------------

STYLE = """body{font-family:-apple-system,system-ui,sans-serif;background:#000;color:#eee;max-width:36rem;margin:2.5rem auto;padding:0 1.2rem;line-height:1.55}
h1{font-size:1.45rem}p,li{color:#bbb}b{color:#fff}input{font:inherit;padding:.6rem .8rem;border-radius:.7rem;border:1px solid #444;background:#111;color:#fff;width:100%;box-sizing:border-box}
.btn{display:inline-block;margin-top:1rem;padding:.75rem 1.3rem;border-radius:999px;background:#f97316;color:#000;font-weight:600;text-decoration:none;border:0;font-size:1rem}
.ghost{background:transparent;color:#f97316;border:1px solid #f97316}code{color:#fff;font-size:.85rem}ol li{margin:.5rem 0}"""


def _page(title: str, body: str, status: int = 200) -> HTMLResponse:
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
           f'content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
           f"<style>{STYLE}</style></head><body>{body}</body></html>")
    return HTMLResponse(doc, status, headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'",
        "Referrer-Policy": "same-origin",  # no-referrer makes browsers send "Origin: null" on the Pair form, which the guard refuses
    })


def _only_lan(request: Request) -> None:
    if not request.scope.get("kocherla_lan"):
        raise HTTPException(404)


@pages.get("/lan/pair")
async def pair_page(request: Request, code: str = ""):
    _only_lan(request)
    lan = _lan(request)
    if request.scope.get("kocherla_device"):
        return RedirectResponse("/lan/welcome", 303)
    if not lan.pairing.code_valid(code):
        return _page("Pairing link expired", "<h1>This pairing link has expired</h1><p>On your PC, press "
                     "<b>Pair a device</b> again and scan the new QR code.</p>", 410)
    return _page("Pair with KOCHERLA AI", f"""
<h1>Pair this device with KOCHERLA AI</h1>
<p>This lets this device use KOCHERLA on your PC over your home Wi-Fi. KOCHERLA keeps running on the PC.</p>
<form method="post" action="/lan/pair">
<input type="hidden" name="code" value="{html.escape(code)}">
<label for="n">Name for this device</label>
<input id="n" name="name" value="iPad" maxlength="40" autocomplete="off">
<button class="btn" type="submit">Pair</button>
</form>""")


@pages.post("/lan/pair")
async def pair_submit(request: Request, code: str = Form(""), name: str = Form("")):
    _only_lan(request)
    lan = _lan(request)
    got = lan.pairing.redeem(code, name)
    security, address = request.app.state.services.security, request.client.host if request.client else ""
    if got is None:
        security.bad_pairing_code(address, request.headers.get("user-agent", ""))
        return _page("Pairing failed", "<h1>That pairing code did not work</h1><p>It may have expired or been used. "
                     "On your PC, press <b>Pair a device</b> again.</p>", 403)
    dev, token = got
    request.app.state.services.store.audit("lan_device_paired", {"device": dev["name"]}, "ok", "paired", True, "network")
    security.paired(dev, address)
    r = RedirectResponse("/lan/welcome", 303)
    r.set_cookie(COOKIE, token, max_age=COOKIE_AGE, path="/", secure=True, httponly=True, samesite="strict")
    return r


@pages.get("/lan/welcome")
async def welcome(request: Request):
    _only_lan(request)
    lan = _lan(request)
    if not request.scope.get("kocherla_device"):
        return RedirectResponse("/", 303)
    fp = html.escape(certs.ca_fingerprint(lan.cert_dir))
    return _page("Paired", f"""
<h1>Paired &#10003;</h1>
<p>Typing works now. For <b>voice</b>, Safari needs to trust this PC once:</p>
<ol>
<li><a class="btn ghost" href="/lan/ca.cer">Download the certificate</a><br>Tap <b>Allow</b>, then <b>Close</b>.</li>
<li>Open <b>Settings</b> &rarr; <b>Profile Downloaded</b> (near the top) &rarr; <b>Install</b>.</li>
<li>Open <b>Settings</b> &rarr; <b>General</b> &rarr; <b>About</b> &rarr; <b>Certificate Trust Settings</b>, and turn on
<b>{html.escape(certs.CA_NAME)}</b>.</li>
</ol>
<p>The certificate only works for addresses on your home network, not for other websites. Its fingerprint starts
<code>{fp}</code>; your PC shows the same in Settings.</p>
<a class="btn" href="/">Open KOCHERLA AI</a>
<p>Tip: bookmark that page in Safari to come back to it.</p>""")


@pages.get("/lan/ca.cer")
async def ca_cert(request: Request):
    _only_lan(request)
    lan = _lan(request)
    return Response(certs.ca_der(lan.cert_dir), media_type="application/x-x509-ca-cert",
                    headers={"Content-Disposition": 'attachment; filename="KOCHERLA-home-CA.cer"',
                             "Cache-Control": "no-store"})
