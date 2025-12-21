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
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import ProfileForm, SignupForm, UserBasicForm
from .models import (
    Appointment,
    AppointmentLog,
    BlogPost,
    Equipment,
    Holiday,
    HeroSlide,
    HomeTestimonial,
    HomeTestimonialSection,
    Profile,
    ServiceBlock,
    ServiceCategory,
    ServiceFAQ,
    ServiceItem,
    ServiceSample,
    ServiceStat,
    ServiceTheme,
    ServiceReview,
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

    ctx["hero_slides"] = HeroSlide.objects.filter(is_active=True).order_by("order", "id")
    ctx["teaser"] = Teaser.objects.filter(is_active=True).order_by("order", "id").first()

    # ✅ فقط سرویس‌های فعال که دسته‌شان هم فعال است
    ctx["newest_items"] = list(
        ServiceItem.objects.filter(
            is_active=True,
            category__is_active=True,
            image__isnull=False,
        ).order_by("-id")[:6]
    )

    ctx["equipment_items"] = list(Equipment.objects.filter(is_active=True).order_by("order", "id"))
    ctx["latest_posts"] = BlogPost.objects.filter(is_published=True).order_by("-published_at", "-id")[:3]

    section = HomeTestimonialSection.objects.filter(is_active=True).order_by("order", "-id").first()
    ctx["home_testimonial_section"] = section

    if section:
        ctx["home_testimonials"] = list(
            HomeTestimonial.objects.filter(is_active=True, section=section)
            .select_related("service", "section")
            .order_by("order", "-id")[:12]
        )
    else:
        ctx["home_testimonials"] = []

    # ✅ ریویوهای تایید شده + فقط خدماتی که دسته‌شان فعال است
    ctx["home_reviews"] = (
        ServiceReview.objects.filter(is_approved=True, service__category__is_active=True)
        .select_related("service", "service__category")
        .order_by("-created_at", "-id")[:6]
    )

    return render(request, "core/home.html", ctx)



def equipment(request):
    items = Equipment.objects.filter(is_active=True).order_by("order", "id")
    return render(request, "core/equipment.html", {"items": items})


def equipment_detail(request, slug):
    item = get_object_or_404(Equipment, slug=slug, is_active=True)
    return render(request, "core/equipment_detail.html", {"item": item})


# =========================
# خدمات
# =========================
def service_category_detail(request, category_slug):
    cat = get_object_or_404(ServiceCategory, slug=category_slug, is_active=True)

    items = (
        ServiceItem.objects.filter(category=cat, is_active=True)
        .select_related("category")
        .prefetch_related("samples", "stats")
        .order_by("order", "id")
    )

    return render(
        request,
        "core/service_detail.html",
        {
            "category": cat,
            "items": items,
            "service_theme": ServiceTheme.get_active(),
        },
    )


def service_item_detail(request, item_slug):
    item = get_object_or_404(
        ServiceItem.objects.select_related("category")
        .prefetch_related(
            "samples",
            "blocks",
            "stats",
            "faqs",
            "blocks__related_services",
            "reviews",
        )
        .filter(is_active=True, category__is_active=True),
        slug=item_slug,
    )

    samples = item.samples.filter(is_active=True).order_by("order", "id")
    blocks = item.blocks.filter(is_active=True).prefetch_related("related_services").order_by("order", "id")
    stats = item.stats.filter(is_active=True).order_by("order", "id")
    faqs = item.faqs.filter(is_active=True).order_by("order", "id")

    reviews = item.reviews.filter(is_approved=True).order_by("-created_at")[:20]

    stats_fallback = None
    if not stats.exists():
        fallback = []
        if getattr(item, "price_info", ""):
            fallback.append({"label": "هزینه", "value": item.price_info, "icon": ""})
        if getattr(item, "durability_info", ""):
            fallback.append({"label": "ماندگاری", "value": item.durability_info, "icon": ""})
        if getattr(item, "downtime_info", ""):
            fallback.append({"label": "دوره نقاهت", "value": item.downtime_info, "icon": ""})
        if getattr(item, "sessions_info", ""):
            fallback.append({"label": "تعداد جلسات", "value": item.sessions_info, "icon": ""})
        if getattr(item, "goal_info", ""):
            fallback.append({"label": "هدف", "value": item.goal_info, "icon": ""})
        stats_fallback = fallback

    return render(
        request,
        "core/service_item_detail.html",
        {
            "item": item,
            "samples": samples,
            "blocks": blocks,
            "stats": stats,
            "stats_fallback": stats_fallback,
            "faqs": faqs,
            "reviews": reviews,
            "service_theme": ServiceTheme.get_active(),
        },
    )


def service_item_detail_in_category(request, category_slug, item_slug):
    """
    صفحه آیتم زیر دسته:
    /services/<category_slug>/<item_slug>/
    این ویو مطمئن می‌شود آیتم واقعاً متعلق به همان دسته است.
    """
    cat = get_object_or_404(ServiceCategory, slug=category_slug, is_active=True)

    item = (
        ServiceItem.objects.select_related("category")
        .prefetch_related(
            "samples",
            "blocks",
            "stats",
            "faqs",
            "blocks__related_services",
            "reviews",
        )
        .filter(is_active=True, category=cat)
        .get(slug=item_slug)
    )

    samples = item.samples.filter(is_active=True).order_by("order", "id")
    blocks = item.blocks.filter(is_active=True).prefetch_related("related_services").order_by("order", "id")
    stats = item.stats.filter(is_active=True).order_by("order", "id")
    faqs = item.faqs.filter(is_active=True).order_by("order", "id")

    reviews = item.reviews.filter(is_approved=True).order_by("-created_at")[:20]

    # fallback: اگر stats خالی بود، از فیلدهای قدیمی پر کن
    stats_fallback = None
    if not stats.exists():
        fallback = []
        if getattr(item, "price_info", ""):
            fallback.append({"label": "هزینه", "value": item.price_info, "icon": ""})
        if getattr(item, "durability_info", ""):
            fallback.append({"label": "ماندگاری", "value": item.durability_info, "icon": ""})
        if getattr(item, "downtime_info", ""):
            fallback.append({"label": "دوره نقاهت", "value": item.downtime_info, "icon": ""})
        if getattr(item, "sessions_info", ""):
            fallback.append({"label": "تعداد جلسات", "value": item.sessions_info, "icon": ""})
        if getattr(item, "goal_info", ""):
            fallback.append({"label": "هدف", "value": item.goal_info, "icon": ""})
        stats_fallback = fallback

    return render(
        request,
        "core/service_item_detail.html",
        {
            "item": item,
            "samples": samples,
            "blocks": blocks,
            "stats": stats,
            "stats_fallback": stats_fallback,
            "faqs": faqs,
            "reviews": reviews,
            "service_theme": ServiceTheme.get_active(),
        },
    )


def search(request):
    q = (request.GET.get("q") or "").strip()

    service_items = ServiceItem.objects.none()
    equipment_items = Equipment.objects.none()
    teasers = Teaser.objects.none()
    categories = ServiceCategory.objects.none()

    if q:
        categories = (
            ServiceCategory.objects.filter(is_active=True)
            .filter(Q(name__icontains=q) | Q(description__icontains=q))
            .order_by("order", "id")
        )

        service_items = (
            ServiceItem.objects.filter(is_active=True, category__is_active=True)
            .select_related("category")
            .filter(
                Q(name__icontains=q)
                | Q(intro__icontains=q)
                | Q(desc__icontains=q)
                | Q(goal_info__icontains=q)
                | Q(top_text__icontains=q)
                | Q(meta_title__icontains=q)
                | Q(meta_description__icontains=q)
            )
            .order_by("order", "id")
        )

        equipment_items = (
            Equipment.objects.filter(is_active=True)
            .filter(Q(name__icontains=q) | Q(desc__icontains=q) | Q(specs__icontains=q))
            .order_by("order", "id")
        )

        teasers = (
            Teaser.objects.filter(is_active=True)
            .filter(Q(title__icontains=q) | Q(subtitle__icontains=q) | Q(cta_text__icontains=q))
            .order_by("order", "id")
        )

    return render(
        request,
        "core/search.html",
        {
            "q": q,
            "service_items": service_items,
            "equipment_items": equipment_items,
            "teasers": teasers,
            "categories": categories,
        },
    )


def about(request):
    return render(request, "core/about.html")


def contact(request):
    return render(request, "core/contact.html")


def rules(request):
    return render(request, "core/rules.html")


def gallery(request):
    qs = ServiceSample.objects.filter(is_active=True).select_related("service", "service__category")

    category = (request.GET.get("category") or "").strip()
    service = (request.GET.get("service") or "").strip()

    if category:
        qs = qs.filter(service__category__slug=category)
    if service:
        qs = qs.filter(service__slug=service)

    categories = ServiceCategory.objects.filter(is_active=True).order_by("order", "id")
    services = ServiceItem.objects.filter(is_active=True).order_by("order", "id")

    return render(
        request,
        "core/gallery.html",
        {
            "samples": qs.order_by("order", "id"),
            "categories": categories,
            "services": services,
            "active_category": category,
            "active_service": service,
        },
    )


# =========================
# BLOG
# =========================
def _model_has_field(model, name: str) -> bool:
    try:
        return any(f.name == name for f in model._meta.get_fields())
    except Exception:
        return False


def blog_list(request):
    qs = BlogPost.objects.filter(is_published=True)

    cat = (request.GET.get("cat") or "").strip()
    if cat and _model_has_field(BlogPost, "category"):
        try:
            qs = qs.filter(category__slug=cat)
        except Exception:
            try:
                qs = qs.filter(category=cat)
            except Exception:
                pass

    q = (request.GET.get("q") or "").strip()
    if q:
        search_q = Q()
        if _model_has_field(BlogPost, "title"):
            search_q |= Q(title__icontains=q)

        for fname in ("excerpt", "body", "content", "desc", "text"):
            if _model_has_field(BlogPost, fname):
                search_q |= Q(**{f"{fname}__icontains": q})

        qs = qs.filter(search_q)

    if _model_has_field(BlogPost, "published_at"):
        qs = qs.order_by("-published_at", "-id")
    else:
        qs = qs.order_by("-id")

    paginator = Paginator(qs, 9)
    page_obj = paginator.get_page(request.GET.get("page"))

    categories = []
    top_categories = []
    if _model_has_field(BlogPost, "category"):
        try:
            categories = (
                BlogPost.objects.filter(is_published=True)
                .values("category__slug", "category__name")
                .annotate(total=Count("id"))
                .order_by("-total", "category__name")
            )
            top_categories = list(categories[:6])
        except Exception:
            categories = []
            top_categories = []

    return render(
        request,
        "core/blog_list.html",
        {
            "page_obj": page_obj,
            "posts": page_obj.object_list,
            "q": q,
            "active_category": cat,
            "categories": categories,
            "top_categories": top_categories,
        },
    )


def blog_detail(request, slug):
    post = get_object_or_404(BlogPost, slug=slug, is_published=True)
    return render(request, "core/blog_detail.html", {"post": post})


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
                    return redirect("home")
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
    return render(request, "core/account_appointments.html", {"appointments": appointments})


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
        "phone": appt.phone if appt else getattr(getattr(request.user, "profile", None), "phone", ""),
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
        Appointment.objects.filter(appointment_date=gdate).values_list("appointment_time", flat=True)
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

    if weekday == 5 and not (9 <= gtime.hour < 13):
        messages.error(request, "پنج‌شنبه‌ها فقط از ساعت ۹ تا ۱۳ فعال است.")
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

        messages.success(request, "نوبت ویرایش شد." if edit_id else "نوبت ثبت شد.")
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
    return JsonResponse({"ok": not exists, "message": "این نام‌کاربری قبلاً ثبت شده است." if exists else ""})


@require_GET
def check_national_id(request):
    nid = (request.GET.get("national_id") or "").strip()
    if not nid or not nid.isdigit() or len(nid) != 10:
        return JsonResponse({"ok": False, "message": "کد ملی باید ۱۰ رقم عددی باشد."})

    exists = Profile.objects.filter(national_id=nid).exists()
    return JsonResponse({"ok": not exists, "message": "این کد ملی قبلاً ثبت شده است." if exists else ""})
