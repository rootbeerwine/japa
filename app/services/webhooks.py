import base64
import hashlib
import hmac

from app.config import settings


def verify_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not settings.intuit_webhook_verifier_token or not signature_header:
        return False
    digest = hmac.new(
        settings.intuit_webhook_verifier_token.encode(),
        raw_body,
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature_header)
