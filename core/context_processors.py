import time
import secrets
import hmac
import hashlib
import urllib.parse

from django.conf import settings


def panel_gate_url(request):
    """
    Generates a signed one-time-ish gate URL to the panel.
    Signature is based on: ts, nonce, (optional exp).
    Panel must validate signature and check TTL.
    """
    shared_key = getattr(settings, "GATE_SHARED_KEY", None)
    if not shared_key:
        return {"PANEL_GATE_URL": ""}

    panel_base = getattr(settings, "PANEL_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
    ttl = int(getattr(settings, "GATE_TOKEN_TTL_SECONDS", 120))

    ts = int(time.time())
    exp = ts + ttl
    nonce = secrets.token_urlsafe(12)

    next_path = (request.GET.get("next") or "/").strip() or "/"

    msg = f"{ts}::{exp}::{nonce}::{next_path}".encode("utf-8")
    sig = hmac.new(shared_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()

    q = urllib.parse.urlencode({"ts": ts, "exp": exp, "nonce": nonce, "sig": sig, "next": next_path})
    return {"PANEL_GATE_URL": f"{panel_base}/gate/?{q}"}


def services_menu(request):
    """
    DB-driven services menu (desktop + mobile + footer)
    - Medical dropdown (category: medical)
    - Beauty surgeries dropdown (category: beauty-surgeries)
    - Beauty services mega menu: root (optional): beauty-services
      and groups: filler-injection, fat-injection, botox, rejuvenation

    RULE:
    - Beauty mega menu shown ONLY if:
      * (root is missing OR root.is_active=True) AND
      * at least one group category is_active=True AND has at least one active item
    """
    try:
        from .models import ServiceCategory, ServiceItem
    except Exception:
        return {}

    # ---- Helpers ----
    def get_cat(slug: str):
        return ServiceCategory.objects.filter(slug=slug, is_active=True).first()

    def get_items_for_cat(cat):
        if not cat:
            return ServiceItem.objects.none()
        return ServiceItem.objects.filter(category=cat, is_active=True).order_by("order", "id")

    # ---- Medical ----
    menu_medical_cat = get_cat("medical")
    menu_medical_items = list(get_items_for_cat(menu_medical_cat))

    # ---- Beauty surgeries ----
    menu_beauty_surgeries_cat = get_cat("beauty-surgeries")
    menu_beauty_surgeries_items = list(get_items_for_cat(menu_beauty_surgeries_cat))

    # ---- Beauty services root (optional but recommended) ----
    # If you create this category in admin, you can turn whole mega menu on/off by is_active.
    root_any = ServiceCategory.objects.filter(slug="beauty-services").first()
    menu_beauty_services_root = root_any if (root_any and root_any.is_active) else None
    root_allows_menu = True if root_any is None else bool(root_any.is_active)

    # ---- Mega groups ----
    group_slugs = ["filler-injection", "fat-injection", "botox", "rejuvenation"]
    group_cats = list(ServiceCategory.objects.filter(slug__in=group_slugs, is_active=True).order_by("order", "id"))

    menu_beauty_groups = []
    for cat in group_cats:
        items = list(ServiceItem.objects.filter(category=cat, is_active=True).order_by("order", "id"))
        # فقط اگر آیتم فعال داشت وارد منو بشه
        if items:
            menu_beauty_groups.append({"cat": cat, "items": items})

    # ---- Show/Hide Mega Menu ----
    # اگر روت خاموش باشد => کلاً منو نمایش داده نشود
    # اگر همه گروه‌ها خالی/خاموش باشند => کلاً منو نمایش داده نشود
    menu_show_beauty_services = bool(root_allows_menu and menu_beauty_groups)

    return {
        "menu_medical_cat": menu_medical_cat,
        "menu_medical_items": menu_medical_items,

        "menu_beauty_surgeries_cat": menu_beauty_surgeries_cat,
        "menu_beauty_surgeries_items": menu_beauty_surgeries_items,

        "menu_beauty_services_root": menu_beauty_services_root,  # برای عنوان دکمه (اگر وجود داشت)
        "menu_beauty_groups": menu_beauty_groups,
        "menu_show_beauty_services": menu_show_beauty_services,
    }
