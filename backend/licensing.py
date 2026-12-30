"""
Offline license key system.

No internet, no server and no third-party service is involved.
Key format:  GPOS-XXXXXXXXXXXX-XXXXXXXXXXXX-...
It carries an HMAC-SHA256 signature derived from LICENSE_SECRET.

You (the software vendor) create keys with `tools/keygen.py` and hand them
to the customer. The software verifies the key entirely offline.
"""
import base64
import hashlib
import hmac
import json
import os
from datetime import datetime

from . import config


def _sign(payload: bytes) -> bytes:
    return hmac.new(config.LICENSE_SECRET, payload, hashlib.sha256).digest()


def generate_key(customer: str, expiry: str = "", edition: str = "full") -> str:
    """
    Build a license key.
      customer : shop name or customer id
      expiry   : 'YYYY-MM-DD' or '' for a lifetime licence
      edition  : 'full' | 'lite' | 'trial'
    """
    payload = json.dumps(
        {"c": customer.strip(), "e": expiry.strip(), "ed": edition},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    sig = _sign(payload)[:12]
    blob = base64.urlsafe_b64encode(payload + b"|" + sig).decode("ascii").rstrip("=")
    groups = [blob[i:i + 12] for i in range(0, len(blob), 12)]
    return "GPOS-" + "-".join(groups)


def parse_key(key: str):
    """Verify a key and return its data, or None if it is not valid.

    Base64 is case sensitive, so the casing of the key is never changed -
    only spaces and dashes are stripped.
    """
    try:
        key = "".join((key or "").split())
        if not key[:5].upper() == "GPOS-":
            return None
        blob = key[5:].replace("-", "")
        return _decode(blob)
    except Exception:
        return None


def _decode(blob: str):
    pad = "=" * (-len(blob) % 4)
    try:
        raw = base64.urlsafe_b64decode(blob + pad)
    except Exception:
        return None
    if b"|" not in raw:
        return None
    payload, sig = raw.rsplit(b"|", 1)
    if not hmac.compare_digest(_sign(payload)[:12], sig):
        return None
    try:
        data = json.loads(payload.decode("utf-8"))
    except Exception:
        return None
    return {
        "customer": data.get("c", ""),
        "expiry": data.get("e", ""),
        "edition": data.get("ed", "full"),
    }


def save_key(key: str) -> bool:
    data = parse_key(key)
    if not data:
        return False
    os.makedirs(config.DATA_DIR, exist_ok=True)
    with open(config.LICENSE_FILE, "w", encoding="utf-8") as fh:
        fh.write(key.strip())
    return True


def read_key() -> str:
    if not os.path.exists(config.LICENSE_FILE):
        return ""
    try:
        with open(config.LICENSE_FILE, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except Exception:
        return ""


def status():
    """
    Current licence state.
    NOTE: the software still runs without a licence; the UI simply shows an
    "unlicensed" badge. Enforce it harder here if you prefer.
    """
    key = read_key()
    if not key:
        return {"licensed": False, "state": "unlicensed",
                "message": "This copy is not licensed.", "customer": "",
                "expiry": "", "edition": ""}
    data = parse_key(key)
    if not data:
        return {"licensed": False, "state": "invalid",
                "message": "The licence key is not valid.", "customer": "",
                "expiry": "", "edition": ""}
    if data["expiry"]:
        try:
            exp = datetime.strptime(data["expiry"], "%Y-%m-%d")
            if datetime.now() > exp:
                return {"licensed": False, "state": "expired",
                        "message": "The licence expired on " + data["expiry"] + ".",
                        **data}
        except ValueError:
            pass
    return {"licensed": True, "state": "active", "message": "Licence is active.",
            **data}
