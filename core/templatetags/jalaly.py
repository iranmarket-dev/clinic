# core/templatetags/jalaly.py
from django import template
from django.utils import timezone
import jdatetime
import datetime

register = template.Library()

def _to_jdatetime(value: datetime.datetime):
    """
    تبدیل datetime یا date گرگوریان به jdatetime.datetime
    ورودی می‌تواند datetime آگاه به timezone، naive datetime یا حتی date باشد.
    """
    if not value:
        return None

    # اگر فقط date بود، تبدیلش می‌کنیم به datetime ساعت 00:00
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        value = datetime.datetime(value.year, value.month, value.day)

    # اگر datetime آگاه به timezone است و USE_TZ=True، آن را به لوکال‌تایم تبدیل کن
    try:
        if hasattr(value, "tzinfo") and value.tzinfo is not None:
            value = timezone.localtime(value)
    except Exception:
        pass

    try:
        return jdatetime.datetime.fromgregorian(
            year=value.year,
            month=value.month,
            day=value.day,
            hour=getattr(value, "hour", 0),
            minute=getattr(value, "minute", 0),
            second=getattr(value, "second", 0),
            microsecond=getattr(value, "microsecond", 0),
        )
    except Exception:
        return None

@register.filter(name="jdate")
def jdate(value, fmt="%Y/%m/%d"):
    """
    تبدیل تاریخ/زمان گرگوریان به رشتهٔ تاریخ جلالی با فرمت دلخواه.
    مثال‌ها در قالب:
      {{ obj.created_at|jdate }}                      -> 1404/07/27
      {{ obj.created_at|jdate:"%Y-%m-%d" }}           -> 1404-07-27
      {{ obj.created_at|jdate:"%d %B %Y" }}           -> 27 مهر 1404  (اگر locale ست باشد)
    """
    jdt = _to_jdatetime(value)
    if not jdt:
        return ""
    try:
        return jdt.strftime(fmt)
    except Exception:
        # fallback
        return f"{jdt.year}/{jdt.month:02d}/{jdt.day:02d}"

@register.filter(name="jdatetime")
def jdatetime_filter(value, fmt="%Y/%m/%d - %H:%M"):
    """
    مثل jdate اما پیش‌فرض شامل ساعت و دقیقه است.
    مثال:
      {{ obj.created_at|jdatetime }}                  -> 1404/07/27 - 13:45
      {{ obj.created_at|jdatetime:"%Y/%m/%d %H:%M:%S" }}
    """
    jdt = _to_jdatetime(value)
    if not jdt:
        return ""
    try:
        return jdt.strftime(fmt)
    except Exception:
        return f"{jdt.year}/{jdt.month:02d}/{jdt.day:02d} - {jdt.hour:02d}:{jdt.minute:02d}"

@register.filter(name="jtime")
def jtime(value, fmt="%H:%M"):
    """
    فقط زمان جلالی را برمی‌گرداند (از روی datetime گرگوریان).
    مثال: {{ obj.created_at|jtime }}  -> 13:45
    """
    jdt = _to_jdatetime(value)
    if not jdt:
        return ""
    try:
        return jdt.strftime(fmt)
    except Exception:
        return f"{jdt.hour:02d}:{jdt.minute:02d}"
