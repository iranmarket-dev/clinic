# core/sms_utils.py
import requests
from django.conf import settings
from .models import SmsTemplate

def render_template(key: str, ctx: dict) -> str:
    defaults = {
        'reserved':  "سرکار خانم/جناب آقای {name}، نوبت شما برای {service} در تاریخ {date} ساعت {time} ثبت شد.",
        'edited':    "سرکار خانم/جناب آقای {name}، نوبت شما به تاریخ {date} ساعت {time} (خدمت: {service}) ویرایش شد.",
        'cancelled': "سرکار خانم/جناب آقای {name}، نوبت شما لغو شد.",
        'reminder':  "سرکار خانم/جناب آقای {name}، یادآوری: فردا ساعت {time} نوبت {service} دارید. لطفاً ۳۰ دقیقه زودتر حضور داشته باشید.",
        'followup':  "سرکار خانم/جناب آقای {name}، از انتخاب شما سپاسگزاریم. در صورت نیاز به راهنمایی با شماره کلینیک تماس بگیرید.",
    }
    try:
        t = SmsTemplate.objects.get(key=key).text
    except SmsTemplate.DoesNotExist:
        t = defaults.get(key, "")
    return t.format(**ctx)

def send_sms(phone: str, text: str) -> dict:
    """
    ارسال پیامک از طریق Kavenegar.
    اگر در settings کلید/سندر نبود، با مقدار پیش‌فرض تست می‌زند.
    """
    api_key = getattr(settings, "KAVENEGAR_API_KEY", "REPLACE-WITH-YOUR-API-KEY")
    sender  = getattr(settings, "KAVENEGAR_SENDER", "10004321")
    url = f"https://api.kavenegar.com/v1/{api_key}/sms/send.json"
    payload = {"receptor": phone, "sender": sender, "message": text}
    try:
        r = requests.post(url, data=payload, timeout=10)
        return {"ok": r.status_code == 200, "status_code": r.status_code, "resp": r.text}
    except Exception as e:
        return {"ok": False, "error": str(e)}
