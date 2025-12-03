# core/context_processors.py
import time, secrets, hmac, hashlib, urllib.parse
from django.conf import settings

def panel_gate_url(request):
    shared_key = getattr(settings, 'GATE_SHARED_KEY', 'CHANGE_THIS_KEY')
    panel_base = getattr(settings, 'PANEL_BASE_URL', 'http://127.0.0.1:8001')

    ts = int(time.time())
    nonce = secrets.token_urlsafe(12)
    msg = f"{ts}::{nonce}".encode()
    sig = hmac.new(shared_key.encode(), msg, hashlib.sha256).hexdigest()

    q = urllib.parse.urlencode({'ts': ts, 'nonce': nonce, 'sig': sig, 'next': '/'})
    return {'PANEL_GATE_URL': f"{panel_base.rstrip('/')}/gate/?{q}"}
