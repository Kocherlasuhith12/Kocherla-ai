"""Certificates for the home-network (iPad / phone) connection.

Safari only lets a page use the microphone on a secure (HTTPS) page, so the
home-network listener speaks HTTPS with certificates made on this computer:

* a small certificate authority ("KOCHERLA AI home CA"), made once. The owner
  installs it on the iPad, once, so Safari trusts the connection. Its name
  constraints limit it to private network addresses and ``.local`` names, so
  even if its key were copied it could not impersonate a real website;
* a server certificate signed by it, naming this computer's current home
  network addresses. It is remade whenever those addresses change; the iPad
  does not need anything new because it trusts the authority, not this file.

Nothing here contacts the internet. The private keys stay in the data folder.
"""
from __future__ import annotations

import datetime as dt
import ipaddress
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

CA_NAME = "KOCHERLA AI home CA"
# Apple accepts server certificates valid for at most 825 days.
SERVER_DAYS = 800
CA_DAYS = 3650
PRIVATE_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")]


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _write_key(path: Path, key) -> None:
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))


def _load_key(path: Path):
    return serialization.load_pem_private_key(path.read_bytes(), password=None)


def ensure_ca(folder: Path) -> tuple[x509.Certificate, object]:
    """The home CA and its key, made on first use."""
    folder.mkdir(parents=True, exist_ok=True)
    cert_f, key_f = folder / "ca.pem", folder / "ca.key"
    if cert_f.exists() and key_f.exists():
        cert = x509.load_pem_x509_certificate(cert_f.read_bytes())
        if cert.not_valid_after_utc > _now() + dt.timedelta(days=30):
            return cert, _load_key(key_f)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CA_NAME),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, "KOCHERLA AI (this computer only)")])
    constraints = x509.NameConstraints(
        permitted_subtrees=[x509.IPAddress(n) for n in PRIVATE_NETS] + [x509.DNSName("local")],
        excluded_subtrees=None,
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(_now() - dt.timedelta(minutes=5))
        .not_valid_after(_now() + dt.timedelta(days=CA_DAYS))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True,
                                     content_commitment=False, key_encipherment=False, data_encipherment=False,
                                     key_agreement=False, encipher_only=False, decipher_only=False), critical=True)
        .add_extension(constraints, critical=False)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .sign(key, hashes.SHA256())
    )
    _write_key(key_f, key)
    cert_f.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    # The old server certificate was signed by a different CA.
    for f in ("server.pem", "server.key"):
        (folder / f).unlink(missing_ok=True)
    return cert, key


def ca_der(folder: Path) -> bytes:
    """The CA certificate in the form iPadOS installs as a profile (.cer)."""
    cert, _ = ensure_ca(folder)
    return cert.public_bytes(serialization.Encoding.DER)


def ca_fingerprint(folder: Path) -> str:
    cert, _ = ensure_ca(folder)
    h = cert.fingerprint(hashes.SHA256()).hex().upper()
    return " ".join(h[i:i + 4] for i in range(0, 16, 4))


def ca_sha256(folder: Path) -> str:
    """The CA certificate's full SHA-256 (hex, lower case), which the Android app pins."""
    cert, _ = ensure_ca(folder)
    return cert.fingerprint(hashes.SHA256()).hex()


def server_names(cert: x509.Certificate) -> tuple[set[str], set[str]]:
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return set(), set()
    return ({str(i) for i in san.get_values_for_type(x509.IPAddress)},
            set(san.get_values_for_type(x509.DNSName)))


def ensure_server_cert(folder: Path, ips: list[str], dns: list[str]) -> tuple[Path, Path]:
    """A server certificate for these addresses, signed by the home CA. Reused while it still
    names exactly these addresses and is not close to expiring."""
    ca, ca_key = ensure_ca(folder)
    cert_f, key_f = folder / "server.pem", folder / "server.key"
    want_ips = {str(ipaddress.ip_address(i)) for i in ips}
    want_dns = set(dns)
    if cert_f.exists() and key_f.exists():
        old = x509.load_pem_x509_certificate(cert_f.read_bytes())
        if (server_names(old) == (want_ips, want_dns) and old.issuer == ca.subject
                and old.not_valid_after_utc > _now() + dt.timedelta(days=30)):
            return cert_f, key_f
    key = ec.generate_private_key(ec.SECP256R1())
    cn = dns[0] if dns else (ips[0] if ips else "kocherla.local")
    san = [x509.IPAddress(ipaddress.ip_address(i)) for i in sorted(want_ips)] + [x509.DNSName(d) for d in dns]
    cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)]))
        .issuer_name(ca.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(_now() - dt.timedelta(minutes=5))
        .not_valid_after(_now() + dt.timedelta(days=SERVER_DAYS))
        .add_extension(x509.SubjectAlternativeName(san), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, key_encipherment=False, key_cert_sign=False,
                                     crl_sign=False, content_commitment=False, data_encipherment=False,
                                     key_agreement=False, encipher_only=False, decipher_only=False), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    _write_key(key_f, key)
    cert_f.write_bytes(cert.public_bytes(serialization.Encoding.PEM) + ca.public_bytes(serialization.Encoding.PEM))
    return cert_f, key_f
