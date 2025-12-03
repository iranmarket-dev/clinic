# core/views.py
import base64
import json
import os
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import IntegrityError, transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    AppointmentEditForm,
    AppointmentForm,
    ProfileForm,
    SignupForm,
    UserBasicForm,
)
from .models import (
    Appointment,
    AppointmentLog,
    Equipment,
    Holiday,
    Profile,
    ServiceCategory,
    ServiceItem,
    Teaser,
)
from .sms_utils import render_template, send_sms

User = get_user_model()


# =========================
# ابزارهای کمکی
# =========================
def _b64u_encode(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _b64u(obj) -> str:
    return _b64u_encode(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )


def _parse_iso_date(s: str):
    try:
        return datetime.fromisoformat(s).date()
    except Exception:
        return None


def _parse_hhmm(s: str):
    try:
        hh, mm = s.split(":")
        return dtime(int(hh), int(mm))
    except Exception:
        return None


def _holidays_path():
    path = getattr(settings, "HOLIDAYS_FILE", None)
    if path:
        return Path(path)
    return Path(os.getcwd()) / "holidays.json"


def _is_holiday(gdate: date) -> bool:
    if Holiday.objects.filter(date=gdate).exists():
        return True
    try:
        fp = _holidays_path()
        if fp.exists():
            data = json.loads(fp.read_text(encoding="utf-8"))
            return gdate.isoformat() in set(data or [])
    except Exception:
        pass
    return False


def _business_slots_for(gdate: date):
    import jdatetime

    j_date = jdatetime.date.fromgregorian(date=gdate)
    weekday = j_date.weekday()  # 0=دوشنبه ... 5=شنبه, 6=یکشنبه

    slots = []

    def add_range(h1, h2):
        for hour in range(h1, h2):
            for minute in (0, 20, 40):
                slots.append(dtime(hour, minute))

    if weekday == 6:  # جمعه
        return []
    elif weekday == 5:  # پنج‌شنبه
        add_range(9, 13)
    else:  # شنبه تا چهارشنبه
        
        add_range(16, 21)

    seen, uniq = set(), []
    for t in slots:
        k = t.strftime("%H:%M")
        if k not in seen:
            uniq.append(t)
            seen.add(k)
    return uniq


def _chunk(iterable, size):
    """تقسیم آرایه به گروه‌های کوچک‌تر (برای اسلایدرها)."""
    buf = []
    for x in iterable:
        buf.append(x)
        if len(buf) == size:
            yield buf
            buf = []
    if buf:
        yield buf


# =========================
# صفحات عمومی
# =========================
def home(request):
    ctx = {}

    # تیزر
    ctx["teaser"] = (
        Teaser.objects.filter(is_active=True).order_by("order", "id").first()
    )

    # جدیدترین خدمات (براساس آخرین ServiceItemهایی که ادمین اضافه کرده و تصویر دارند)
    newest_services = (
        ServiceItem.objects.filter(is_active=True, image__isnull=False)
        .order_by("-id")[:6]
    )
    ctx["newest_service_groups"] = list(_chunk(newest_services, 3))

    # تجهیزات → هر اسلاید ۳ کارت
    equips = Equipment.objects.filter(is_active=True).order_by("order", "id")
    ctx["equipment_groups"] = list(_chunk(equips, 3))

    # برای منو/صفحات خدمات از ادمین استفاده می‌کنیم
    return render(request, "core/home.html", ctx)


def equipment(request):
    items = Equipment.objects.filter(is_active=True).order_by("order", "id")
    return render(request, "core/equipment.html", {"items": items})


def equipment_detail(request, slug):
    item = get_object_or_404(Equipment, slug=slug, is_active=True)
    return render(request, "core/equipment_detail.html", {"item": item})


def service_detail(request, category):
    # category از URL یک slug است؛ باید بر اساس slug آبجکت را بگیریم
    cat = get_object_or_404(ServiceCategory, slug=category, is_active=True)
    items = (
        ServiceItem.objects.filter(category=cat, is_active=True)
        .prefetch_related("samples")
        .order_by("order", "id")
    )
    return render(
        request,
        "core/service_detail.html",
        {
            "category": cat,
            "items": items,
        },
    )

def service_item_detail(request, slug):
    item = get_object_or_404(ServiceItem, slug=slug, is_active=True)
    samples = item.samples.filter(is_active=True).order_by("order", "id")
    return render(request, "core/service_item_detail.html", {
        "item": item,
        "samples": samples,
    })

# =========================
# احراز هویت
# =========================
def custom_login(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, "خوش آمدید.")
            return redirect("home")
        messages.error(request, "نام کاربری یا رمز عبور نادرست است.")
    else:
        form = AuthenticationForm()
    return render(request, "registration/login.html", {"form": form})


def signup(request):
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()
                    auth_login(request, user)
                    messages.success(request, "ثبت‌نام شما با موفقیت انجام شد!")
                    return redirect("account_profile")
            except IntegrityError:
                messages.error(request, "خطا در ایجاد حساب. لطفاً مجدد تلاش کنید.")
            except Exception as e:
                messages.error(request, "بروز خطا: " + str(e))
        else:
            messages.error(request, "فرم را کامل بررسی کنید.")
    else:
        form = SignupForm()
    return render(request, "registration/signup.html", {"form": form})


# =========================
# حساب کاربری
# =========================
@login_required
def account(request):
    return render(request, "core/account.html")


@login_required
def account_security(request):
    return render(request, "core/account_security.html")


@login_required
def account_billing(request):
    return render(request, "core/account_billing.html", {"invoices": []})


@login_required
def account_files(request):
    return render(request, "core/account_files.html", {"user_files": []})


@login_required
def account_profile(request):
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)

    if request.method == "POST":
        uf = UserBasicForm(request.POST, instance=user)
        pf = ProfileForm(request.POST, instance=profile)
        if uf.is_valid() and pf.is_valid():
            uf.save()
            pf.save()
            messages.success(request, "پروفایل با موفقیت بروزرسانی شد.")
            return redirect("account_profile")
        messages.error(request, "خطاهای فرم را بررسی کنید.")
    else:
        uf = UserBasicForm(instance=user)
        pf = ProfileForm(instance=profile)

    return render(request, "core/account_profile.html", {"uf": uf, "pf": pf})


# =========================
# نوبت‌ها
# =========================
@login_required
def account_appointments(request):
    appointments = Appointment.objects.filter(user=request.user).order_by("-created_at")
    return render(
        request,
        "core/account_appointments.html",
        {"appointments": appointments},
    )


@login_required
def cancel_appointment(request, appointment_id):
    appt = get_object_or_404(Appointment, id=appointment_id, user=request.user)
    if appt.status not in ["cancelled", "completed"]:
        Appointment.objects.filter(id=appointment_id).update(status="cancelled")
        messages.success(request, "نوبت با موفقیت لغو شد.")
    return redirect("account_appointments")


# =========================
# دریافت / ویرایش نوبت
# =========================
@login_required
def booking_page(request):
    import jdatetime

    today = date.today()
    edit_id = request.GET.get("edit")
    appt = None

    if edit_id:
        appt = get_object_or_404(Appointment, pk=edit_id, user=request.user)

    days = []
    for i in range(14):
        g = today + timedelta(days=i)
        j = jdatetime.date.fromgregorian(date=g)
        days.append(
            {
                "iso": g.strftime("%Y-%m-%d"),
                "jalali": j.strftime("%Y/%m/%d"),
                "weekday": j.strftime("%A"),
            }
        )

    initial = {
        "name": appt.name if appt else (request.user.get_full_name() or request.user.username),
        "phone": appt.phone
        if appt
        else getattr(getattr(request.user, "profile", None), "phone", ""),
    }

    return render(
        request,
        "core/booking_page.html",
        {
            "days": days,
            "edit_appt": appt,
            "initial": initial,
        },
    )


@login_required
@require_GET
def timeslots_partial(request):
    qs_date = request.GET.get("date")
    if not qs_date:
        return HttpResponseBadRequest("date required")

    try:
        gdate = datetime.fromisoformat(qs_date).date()
    except Exception:
        return HttpResponseBadRequest("bad date")

    all_slots = _business_slots_for(gdate)
    is_holiday = _is_holiday(gdate)
    taken = set(
        Appointment.objects.filter(appointment_date=gdate).values_list(
            "appointment_time", flat=True
        )
    )

    return render(
        request,
        "core/_timeslots.html",
        {
            "gdate": gdate,
            "is_holiday": is_holiday,
            "all_slots": all_slots,
            "taken": taken,
        },
    )


@login_required
@require_POST
def submit_booking(request):
    name = (request.POST.get("name") or "").strip()
    phone = (request.POST.get("phone") or "").strip()
    date_str = (request.POST.get("date") or "").strip()
    time_str = (request.POST.get("time") or "").strip()
    edit_id = request.POST.get("edit_id")

    if not (name and phone and date_str and time_str):
        messages.error(request, "لطفاً همه‌ی فیلدها را پر کنید.")
        return redirect("booking_page")

    try:
        gdate = datetime.fromisoformat(date_str).date()
        gtime = datetime.strptime(time_str, "%H:%M").time()
    except Exception:
        messages.error(request, "فرمت تاریخ یا ساعت نادرست است.")
        return redirect("booking_page")

    import jdatetime

    j_date = jdatetime.date.fromgregorian(date=gdate)
    weekday = j_date.weekday()

    if weekday == 6 or _is_holiday(gdate):
        messages.error(request, "این تاریخ تعطیل است.")
        return redirect("booking_page")

    if weekday == 5 and not (8 <= gtime.hour < 13):
        messages.error(request, "پنج‌شنبه‌ها فقط از ساعت ۸ تا ۱۳ فعال است.")
        return redirect("booking_page")

    if edit_id:
        appt = get_object_or_404(Appointment, pk=edit_id, user=request.user)
        appt.name = name
        appt.phone = phone
        appt.appointment_date = gdate
        appt.appointment_time = gtime
        appt.status = "edited"
        key = "edited"
    else:
        appt = Appointment(
            user=request.user,
            name=name,
            phone=phone,
            appointment_date=gdate,
            appointment_time=gtime,
            status="reserved",
        )
        key = "reserved"

    try:
        with transaction.atomic():
            appt.save()
            AppointmentLog.objects.create(
                appointment=appt,
                action="updated" if edit_id else "created",
                description=("ویرایش از کاربر" if edit_id else "رزرو جدید"),
                changed_by=request.user,
            )

        ctx = {
            "name": appt.name,
            "date": appt.jalali_date(),
            "time": appt.appointment_time.strftime("%H:%M"),
            "service": appt.get_service_type_display(),
        }
        send_sms(appt.phone, render_template(key, ctx))

        messages.success(
            request,
            "نوبت ویرایش شد." if edit_id else "نوبت ثبت شد.",
        )
        return redirect("account_appointments")
    except Exception as e:
        messages.error(request, f"خطا در ذخیره نوبت: {e}")
        return redirect("booking_page")


# =========================
# APIهای کوچک AJAX
# =========================
@require_GET
def check_username(request):
    u = (request.GET.get("username") or "").strip()
    if not u:
        return JsonResponse({"ok": False, "message": "نام کاربری را وارد کنید."})
    exists = User.objects.filter(username__iexact=u).exists()
    return JsonResponse(
        {
            "ok": not exists,
            "message": "این نام‌کاربری قبلاً ثبت شده است." if exists else "",
        }
    )


@require_GET
def check_national_id(request):
    nid = (request.GET.get("national_id") or "").strip()
    if not nid or not nid.isdigit() or len(nid) != 10:
        return JsonResponse(
            {"ok": False, "message": "کد ملی باید ۱۰ رقم عددی باشد."}
        )
    exists = Profile.objects.filter(national_id=nid).exists()
    return JsonResponse(
        {
            "ok": not exists,
            "message": "این کد ملی قبلاً ثبت شده است." if exists else "",
        }
    )
