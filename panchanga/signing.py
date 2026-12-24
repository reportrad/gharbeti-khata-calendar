"""Signs the calendar file the way phones check it: ECDSA on the P-256 curve with SHA-256."""
import base64
from typing import Optional, Tuple

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

KEY_NAME = "calendar-1"
_ALGORITHM = ec.ECDSA(hashes.SHA256())


class WrongKey(ValueError):
    """The secret isn't the key that the calendar needs. The message never repeats any of it."""


def read_key(pem: str) -> ec.EllipticCurvePrivateKey:
    if not pem.strip():
        raise WrongKey("this repository has no secret with the name CALENDAR_KEY")
    try:
        key = serialization.load_pem_private_key(pem.strip().encode() + b"\n", password=None)
    except (ValueError, TypeError):
        raise WrongKey("CALENDAR_KEY is not a private key. Paste all of it, with its first and last line") from None
    if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
        raise WrongKey("CALENDAR_KEY is a key of another kind")
    return key


def public_key_text(key: ec.EllipticCurvePrivateKey) -> str:
    """The public half, as it goes into the app: X.509 in Base64, on one line. It is not a secret."""
    public = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return base64.b64encode(public).decode()


def sign(text: str, key: ec.EllipticCurvePrivateKey) -> str:
    signature = base64.b64encode(key.sign(text.encode(), _ALGORITHM)).decode()
    return f"{text}signature {KEY_NAME} {signature}\n"


def split(signed: str) -> Tuple[str, Optional[str]]:
    """(the calendar, its signature line). The line is None when there is none."""
    text, mark, line = signed.rpartition("\nsignature ")
    return (text + "\n", line.removesuffix("\n")) if mark else (signed, None)


def is_signed_by(signed: str, key: ec.EllipticCurvePrivateKey) -> bool:
    text, line = split(signed)
    if line is None or not line.startswith(f"{KEY_NAME} "):
        return False
    try:
        key.public_key().verify(base64.b64decode(line.split(" ")[1], validate=True), text.encode(), _ALGORITHM)
    except (InvalidSignature, ValueError):
        return False
    return True
