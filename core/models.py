# core/models.py
from datetime import datetime, date, time, timedelta

import jdatetime
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


# =========================
# Appointment
# =========================
class Appointment(models.Model):
    CHANNEL_CHOICES = [
        ("video", "ویزیت تصویری"),
        ("phone", "تماس تلفنی"),
        ("whatsapp", "واتس‌اپ"),
        ("clinic", "حضور در کلینیک"),
    ]
    STATUS_CHOICES = [
        ("reserved", "رزرو شده"),
        ("edited", "ویرایش شده"),
        ("completed", "انجام شده"),
        ("cancelled", "لغو شده"),
    ]
    SERVICE_CHOICES = [
        ("botox", "تزریق بوتاکس"),
        ("filler", "تزریق فیلر و ژل"),
        ("fat_injection", "تزریق چربی"),
        ("mesotherapy", "مزوتراپی پوست و مو"),
        ("prp", "تزریق پی‌آرپی"),
        ("contour", "کانتور کامل صورت"),
        ("tumor_surgery", "جراحی تومور و کیست پوستی"),
        ("laser_surgery", "جراحی لیزر خال و توده پوستی"),
        ("lip_surgery", "جراحی سانترال لب"),
        ("eyelid_surgery", "جراحی پلک"),
        ("face_lift", "جراحی لیفت ابرو و صورت"),
        ("co2_acne", "درمان اسکار آکنه با لیزر CO₂"),
        ("co2_scar", "درمان اسکار زخم و بخیه"),
        ("co2_stretch", "درمان استریا"),
        ("co2_rejuvenation", "جوان‌سازی با لیزر CO₂"),
        ("consultation", "مشاوره تخصصی"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="appointments",
        verbose_name="کاربر",
    )
    name = models.CharField(max_length=120, verbose_name="نام و نام خانوادگی")
    phone = models.CharField(max_length=20, verbose_name="شماره تلفن")
    appointment_date = models.DateField(verbose_name="تاریخ نوبت", default=date.today)
    appointment_time = models.TimeField(verbose_name="زمان نوبت", default=time(9, 0))
    service_type = models.CharField(
        max_length=50,
        choices=SERVICE_CHOICES,
        default="consultation",
        verbose_name="نوع خدمت",
    )
    channel = models.CharField(
        max_length=20,
        choices=CHANNEL_CHOICES,
        default="clinic",
        verbose_name="نوع ویزیت",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="reserved",
        verbose_name="وضعیت",
    )
    subject = models.CharField(max_length=200, blank=True, verbose_name="موضوع")
    message = models.TextField(blank=True, verbose_name="توضیحات اضافی")
    reminder_sent = models.BooleanField(default=False, verbose_name="یادآور شب قبل ارسال شد؟")
    followup_sent = models.BooleanField(default=False, verbose_name="پیگیری روز بعد ارسال شد؟")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="آخرین بروزرسانی")

    class Meta:
        verbose_name = "نوبت"
        verbose_name_plural = "نوبت‌ها"
        ordering = ["-appointment_date", "-appointment_time"]

        # -------------------------
        # ✅ انتخاب سیاست رزرو
        # -------------------------

        # حالت A) کلینیک در هر تاریخ/ساعت فقط یک نوبت (رایج برای یک پزشک)
        constraints = [
            models.UniqueConstraint(
                fields=["appointment_date", "appointment_time"],
                name="uniq_clinic_slot",
            ),
        ]

        # حالت B) هر کاربر در هر تاریخ/ساعت فقط یک نوبت (اگر کلینیک چند پزشک/چند اتاقه شود)
        # constraints = [
        #     models.UniqueConstraint(
        #         fields=["user", "appointment_date", "appointment_time"],
        #         name="uniq_user_slot",
        #     ),
        # ]

        indexes = [
            models.Index(fields=["appointment_date", "appointment_time"]),
            models.Index(fields=["status"]),
            models.Index(fields=["user"]),
        ]

    def __str__(self):
        return f"{self.name} - {self.get_service_type_display()} - {self.appointment_date} {self.appointment_time}"

    def get_absolute_url(self):
        return reverse("appointment_detail", kwargs={"appointment_id": self.pk})

    def clean(self):
        errors = {}

        if self.appointment_date and self.appointment_date < date.today():
            errors["appointment_date"] = "تاریخ نوبت نمی‌تواند در گذشته باشد."

        # هماهنگ با business hours در views:
        # شنبه تا چهارشنبه: 16-21
        # پنج‌شنبه: 9-13
        # جمعه: تعطیل
        if self.appointment_time and self.appointment_date:
            # weekday میلادی: Mon=0 ... Sun=6
            # ولی در views از jdatetime.weekday استفاده کردی.
            # اینجا هم دقیقاً مثل views با جلالی محاسبه می‌کنیم:
            try:
                j_date = jdatetime.date.fromgregorian(date=self.appointment_date)
                j_weekday = j_date.weekday()  # 0=دوشنبه ... 5=شنبه, 6=یکشنبه
            except Exception:
                j_weekday = None

            h = self.appointment_time.hour

            if j_weekday == 6:  # جمعه
                errors["appointment_date"] = "جمعه‌ها کلینیک تعطیل است."
            elif j_weekday == 5:  # پنج‌شنبه
                if not (9 <= h < 13):
                    errors["appointment_time"] = "پنج‌شنبه‌ها فقط بین ۹ تا ۱۳ نوبت می‌دهیم."
            else:  # شنبه تا چهارشنبه
                if not (16 <= h < 21):
                    errors["appointment_time"] = "شنبه تا چهارشنبه فقط بین ۱۶ تا ۲۱ نوبت می‌دهیم."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_past_due(self):
        now = timezone.now()
        appt_dt = timezone.make_aware(datetime.combine(self.appointment_date, self.appointment_time))
        return now > appt_dt

    def is_cancellable_one_hour_before(self):
        now = timezone.now()
        appt_dt = timezone.make_aware(datetime.combine(self.appointment_date, self.appointment_time))
        return (appt_dt - now) >= timedelta(hours=1)

    def display_datetime(self):
        return f"{self.appointment_date} ساعت {self.appointment_time}"

    def jalali_date(self):
        if not self.appointment_date:
            return ""
        j = jdatetime.date.fromgregorian(date=self.appointment_date)
        return j.strftime("%Y/%m/%d")


# =========================
# Profile
# =========================
class Profile(models.Model):
    GENDER_CHOICES = [("male", "مرد"), ("female", "زن")]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="کاربر",
    )
    national_id = models.CharField("کد ملی", max_length=10, unique=True, blank=True, null=True)
    age = models.PositiveSmallIntegerField("سن (سال)", null=True, blank=True)
    gender = models.CharField("جنسیت", max_length=10, choices=GENDER_CHOICES, blank=True)
    phone = models.CharField("تلفن همراه", max_length=20, blank=True)
    emergency_phone = models.CharField("تلفن ضروری", max_length=20, blank=True)
    address = models.TextField("آدرس", blank=True)
    medical_history = models.TextField(
        "سابقه پزشکی",
        blank=True,
        help_text="بیماری‌های زمینه‌ای، حساسیت‌ها، داروهای مصرفی و ...",
    )
    allergies = models.TextField("حساسیت‌ها", blank=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="آخرین بروزرسانی")

    class Meta:
        verbose_name = "پروفایل"
        verbose_name_plural = "پروفایل‌ها"

    def __str__(self):
        return f"پروفایل {self.user.get_full_name() or self.user.username}"

    def clean(self):
        errors = {}
        if self.national_id and len(self.national_id) != 10:
            errors["national_id"] = "کد ملی باید ۱۰ رقمی باشد."
        if errors:
            raise ValidationError(errors)


# =========================
# Appointment Log
# =========================
class AppointmentLog(models.Model):
    ACTION_CHOICES = [
        ("created", "ایجاد"),
        ("updated", "بروزرسانی"),
        ("cancelled", "لغو"),
        ("confirmed", "تأیید"),
        ("completed", "انجام شده"),
    ]

    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.CASCADE,
        related_name="logs",
        verbose_name="نوبت",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name="عمل")
    description = models.TextField(blank=True, verbose_name="توضیحات")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="تغییر دهنده",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ تغییر")

    class Meta:
        verbose_name = "لاگ نوبت"
        verbose_name_plural = "لاگ‌های نوبت"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_action_display()} - {self.appointment}"


# =========================
# Holiday / SmsTemplate
# =========================
class Holiday(models.Model):
    date = models.DateField(unique=True, verbose_name="تاریخ تعطیل (میلادی)")
    title = models.CharField(max_length=120, verbose_name="عنوان")

    class Meta:
        verbose_name = "تعطیلی"
        verbose_name_plural = "تعطیلی‌ها"
        ordering = ["date"]

    def __str__(self):
        return f"{self.title} - {self.date.isoformat()}"


class SmsTemplate(models.Model):
    KEY_CHOICES = [
        ("reserved", "ثبت نوبت"),
        ("edited", "ویرایش نوبت"),
        ("cancelled", "لغو نوبت"),
        ("reminder", "یادآور شب قبل"),
        ("followup", "پیگیری روز بعد"),
    ]
    key = models.CharField(max_length=20, choices=KEY_CHOICES, unique=True, verbose_name="نوع پیام")
    text = models.TextField(verbose_name="متن پیام (Placeholder: {name} {date} {time} {service})")

    class Meta:
        verbose_name = "قالب پیامک"
        verbose_name_plural = "قالب‌های پیامک"

    def __str__(self):
        return f"{self.get_key_display()}"


# =========================
# Signals: auto create profile
# =========================
User = get_user_model()


@receiver(post_save, sender=User)
def ensure_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
    else:
        # اگر به هر دلیلی پروفایل وجود نداشت
        Profile.objects.get_or_create(user=instance)


# =========================
# Equipment / Teaser
# =========================
class Equipment(models.Model):
    name = models.CharField("نام دستگاه", max_length=200)
    slug = models.SlugField("اسلاگ", unique=True, allow_unicode=True, blank=True)
    desc = models.TextField("توضیحات", blank=True)
    specs = models.TextField("ویژگی‌ها", blank=True)
    image = models.ImageField("تصویر", upload_to="equip/")
    is_active = models.BooleanField("نمایش در سایت", default=True)
    order = models.PositiveIntegerField("ترتیب نمایش", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "تجهیز"
        verbose_name_plural = "تجهیزات"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)


class Teaser(models.Model):
    title = models.CharField("تیتر", max_length=120, blank=True)
    subtitle = models.CharField("زیرتیتر", max_length=200, blank=True)
    poster = models.ImageField("پوستر", upload_to="home/", blank=True, null=True)
    video_mp4 = models.FileField("ویدیو MP4", upload_to="home/", blank=True, null=True)
    video_webm = models.FileField("ویدیو WebM", upload_to="home/", blank=True, null=True)
    cta_text = models.CharField("متن دکمه", max_length=60, blank=True)
    cta_url = models.URLField("لینک دکمه", blank=True)
    is_active = models.BooleanField("نمایش در سایت", default=True)
    order = models.PositiveIntegerField("ترتیب نمایش", default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "تیزر"
        verbose_name_plural = "تیزرها"

    def __str__(self):
        return self.title or f"Teaser #{self.pk}"

    @property
    def has_video(self):
        return bool(self.video_mp4 or self.video_webm)


# =========================
# Services
# =========================
class ServiceCategory(models.Model):
    name = models.CharField("نام دسته", max_length=120)
    slug = models.SlugField("اسلاگ", max_length=140, unique=True, allow_unicode=True, blank=True)
    description = models.TextField("توضیح", blank=True)
    cover = models.ImageField("کاور دسته", upload_to="services/covers/", blank=True, null=True)
    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "دسته خدمات"
        verbose_name_plural = "دسته‌های خدمات"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)


class ServiceItem(models.Model):
    category = models.ForeignKey(ServiceCategory, on_delete=models.CASCADE, related_name="items", verbose_name="دسته")
    name = models.CharField("نام خدمت", max_length=140)
    slug = models.SlugField("اسلاگ", max_length=160, unique=True, allow_unicode=True, blank=True)

    intro = models.TextField("خلاصه کوتاه", blank=True, help_text="۱ تا ۳ خط برای کارت/تیزر این خدمت (اختیاری)")
    top_text = models.TextField("متن بالای صفحه", blank=True, help_text="بالای صفحه سمت راست (چند پاراگراف)")
    top_points = models.TextField("بولت‌های بالای صفحه", blank=True, help_text="هر خط یک مورد")
    desc = models.TextField("ادامه توضیحات", blank=True, help_text="بدنه اصلی (Markdown)")

    mid_image = models.ImageField("عکس وسط متن", upload_to="services/mid/", blank=True, null=True)
    mid_image_caption = models.CharField("کپشن عکس وسط (اختیاری)", max_length=200, blank=True)

    cta_text = models.TextField("متن بنر CTA", blank=True)
    cta_button_text = models.CharField("متن دکمه CTA", max_length=60, blank=True, default="دریافت نوبت")
    cta_button_url = models.URLField("لینک دکمه CTA (اختیاری)", blank=True, help_text="اگر خالی باشد به صفحه booking می‌رود")

    image = models.ImageField("تصویر کاور", upload_to="services/items/", blank=True, null=True)

    video_mp4 = models.FileField("ویدئوی توضیح دکتر (MP4)", upload_to="services/videos/", blank=True, null=True)
    video_poster = models.ImageField("پوستر ویدئو (اختیاری)", upload_to="services/videos/posters/", blank=True, null=True)
    video_url = models.URLField("لینک ویدئو (Embed)", blank=True, help_text="لینک embed (آپارات/یوتیوب)")

    meta_title = models.CharField("Meta Title (اختیاری)", max_length=140, blank=True)
    meta_description = models.CharField("Meta Description (اختیاری)", max_length=200, blank=True)

    price_info = models.CharField("هزینه خدمت", max_length=200, blank=True)
    durability_info = models.CharField("ماندگاری", max_length=200, blank=True)
    downtime_info = models.CharField("دوره نقاهت", max_length=200, blank=True)
    goal_info = models.CharField("هدف", max_length=200, blank=True)
    sessions_info = models.CharField("تعداد جلسات", max_length=200, blank=True)

    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "آیتم خدمت"
        verbose_name_plural = "آیتم‌های خدمت"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("service_item_detail", kwargs={"item_slug": self.slug})


class ServiceStat(models.Model):
    service = models.ForeignKey(ServiceItem, on_delete=models.CASCADE, related_name="stats", verbose_name="خدمت")
    label = models.CharField("عنوان", max_length=80)
    value = models.CharField("مقدار", max_length=120)
    icon = models.CharField("کلاس آیکن (اختیاری)", max_length=50, blank=True, help_text="مثلاً: bi bi-clock / fa fa-star")
    order = models.PositiveIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "آیتم باکس اطلاعات"
        verbose_name_plural = "باکس‌های اطلاعات"

    def __str__(self):
        return f"{self.service.name} - {self.label}"


class ServiceFAQ(models.Model):
    service = models.ForeignKey(ServiceItem, on_delete=models.CASCADE, related_name="faqs", verbose_name="خدمت")
    question = models.CharField("سوال", max_length=200)
    answer = models.TextField("پاسخ")
    order = models.PositiveIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "سوال متداول"
        verbose_name_plural = "سوالات متداول"

    def __str__(self):
        return f"{self.service.name} - {self.question}"


class ServiceBlock(models.Model):
    BLOCK_TYPES = [
        ("text", "متن"),
        ("image", "تصویر"),
        ("cta", "دکمه/مشاوره"),
        ("promo", "تبلیغ/پیشنهاد خدمات دیگر"),
        ("divider", "جداکننده"),
    ]

    service = models.ForeignKey(ServiceItem, on_delete=models.CASCADE, related_name="blocks", verbose_name="خدمت")
    type = models.CharField("نوع بلوک", max_length=20, choices=BLOCK_TYPES)
    order = models.PositiveIntegerField("ترتیب", default=0)
    title = models.CharField("تیتر (اختیاری)", max_length=140, blank=True)

    text = models.TextField("متن", blank=True, help_text="پشتیبانی از Markdown")

    image = models.ImageField("تصویر", upload_to="services/blocks/", blank=True, null=True)
    caption = models.CharField("زیرنویس تصویر", max_length=200, blank=True)

    cta_text = models.TextField("متن CTA", blank=True)
    cta_button_text = models.CharField("متن دکمه", max_length=60, blank=True, default="دریافت نوبت")

    related_services = models.ManyToManyField(
        ServiceItem,
        blank=True,
        related_name="promoted_in_blocks",
        verbose_name="خدمات پیشنهادی",
    )

    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "بلوک خدمت"
        verbose_name_plural = "بلوک‌های خدمت"

    def __str__(self):
        return f"{self.service.name} - {self.get_type_display()}"


class ServiceSample(models.Model):
    service = models.ForeignKey(ServiceItem, related_name="samples", on_delete=models.CASCADE, verbose_name="خدمت")

    title = models.CharField("عنوان (اختیاری)", max_length=120, blank=True)
    image = models.ImageField("تصویر (اختیاری)", upload_to="services/samples/%Y/%m/", blank=True, null=True)

    video_url = models.URLField("لینک ویدئو (اختیاری)", blank=True, help_text="لینک embed (در صورت نیاز)")
    video_mp4 = models.FileField("ویدئوی آپلودی (اختیاری)", upload_to="services/samples/videos/%Y/%m/", blank=True, null=True)

    alt = models.CharField("متن جایگزین (ALT)", max_length=120, blank=True)

    order = models.PositiveIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "نمونه‌کار خدمت"
        verbose_name_plural = "نمونه‌کارهای خدمت"

    def __str__(self):
        return f"{self.service.name} sample #{self.pk}"

    def clean(self):
        # حداقل یکی از image یا video باید پر باشد
        if not self.image and not self.video_url and not self.video_mp4:
            raise ValidationError({"image": "حداقل یک تصویر یا ویدئو برای نمونه‌کار لازم است."})


class ServiceTheme(models.Model):
    title = models.CharField("عنوان", max_length=80, default="تم پیش‌فرض خدمات")
    is_active = models.BooleanField("فعال", default=True)

    primary = models.CharField("رنگ اصلی", max_length=20, default="#0d6efd")
    text = models.CharField("رنگ متن", max_length=20, default="#212529")
    muted = models.CharField("رنگ متن کم‌رنگ", max_length=20, default="#6c757d")
    surface = models.CharField("رنگ پس‌زمینه کارت‌ها", max_length=20, default="#ffffff")
    border = models.CharField("رنگ بوردر", max_length=20, default="#e9ecef")

    cta_bg = models.CharField("پس‌زمینه CTA", max_length=20, default="#f1f7ff")
    cta_text = models.CharField("متن CTA", max_length=20, default="#0b2a4a")
    cta_btn_bg = models.CharField("پس‌زمینه دکمه CTA", max_length=20, default="#0d6efd")
    cta_btn_text = models.CharField("متن دکمه CTA", max_length=20, default="#ffffff")

    info_bg = models.CharField("پس‌زمینه باکس‌های اطلاعات", max_length=20, default="#f8f9fa")
    info_title = models.CharField("عنوان باکس‌های اطلاعات", max_length=20, default="#6c757d")
    info_value = models.CharField("مقدار باکس‌های اطلاعات", max_length=20, default="#212529")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "تم خدمات"
        verbose_name_plural = "تم خدمات"

    def __str__(self):
        return self.title

    @classmethod
    def get_active(cls):
        obj = cls.objects.filter(is_active=True).order_by("-id").first()
        return obj or cls()


class HeroSlide(models.Model):
    title = models.CharField("عنوان", max_length=200, blank=True)
    subtitle = models.CharField("زیرعنوان", max_length=240, blank=True)

    bottom_box_title = models.CharField("عنوان باکس پایین", max_length=200, blank=True)
    bottom_box_text = models.TextField("متن باکس پایین", blank=True, help_text="می‌تونی Markdown بنویسی.")

    image = models.ImageField("عکس اسلاید", upload_to="hero/", blank=False, null=False)

    order = models.PositiveIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "اسلاید صفحه اول"
        verbose_name_plural = "اسلایدهای صفحه اول"

    def __str__(self):
        return self.title or f"Hero Slide #{self.pk}"


# =========================
# Blog + Reviews
# =========================
class BlogPost(models.Model):
    title = models.CharField("عنوان", max_length=200)
    slug = models.SlugField("اسلاگ", max_length=220, unique=True)
    excerpt = models.TextField("خلاصه", blank=True)
    body = models.TextField("متن", blank=True)
    cover = models.ImageField("کاور", upload_to="blog/covers/", blank=True, null=True)

    is_published = models.BooleanField("منتشر شده", default=False)
    published_at = models.DateTimeField("تاریخ انتشار", blank=True, null=True)

    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("ویرایش", auto_now=True)

    class Meta:
        ordering = ("-published_at", "-id")
        verbose_name = "پست وبلاگ"
        verbose_name_plural = "پست‌های وبلاگ"

    def __str__(self):
        return self.title

    def publish(self):
        self.is_published = True
        if not self.published_at:
            self.published_at = timezone.now()
        self.save(update_fields=["is_published", "published_at"])


class ServiceReview(models.Model):
    service = models.ForeignKey(
        ServiceItem,
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name="خدمت",
    )
    name = models.CharField("نام", max_length=80, blank=True)
    rating = models.PositiveSmallIntegerField("امتیاز (1 تا 5)", default=5)
    text = models.TextField("متن نظر")

    is_approved = models.BooleanField("تایید شده", default=False)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "نظر خدمت"
        verbose_name_plural = "نظرات خدمات"

    def __str__(self):
        return f"{self.service.name} - {self.rating}/5"


# =========================
# Home Testimonials
# =========================
class HomeTestimonialSection(models.Model):
    title = models.CharField("عنوان سکشن", max_length=200, default="چرا از خدمات کلینیک اسفند استفاده کنم؟")
    subtitle = models.CharField("زیرعنوان", max_length=300, blank=True, default="از زبان مراجعین بخوانید.")
    background = models.ImageField("عکس بکگراند (سمت چپ)", upload_to="home/testimonials/", blank=True, null=True)

    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("order", "-id")
        verbose_name = "سکشن نظرات صفحه اصلی"
        verbose_name_plural = "سکشن نظرات صفحه اصلی"

    def __str__(self):
        return self.title


class HomeTestimonial(models.Model):
    TYPE_CHOICES = [
        ("text", "متنی"),
        ("image", "تصویری"),
        ("video", "ویدئویی"),
    ]

    section = models.ForeignKey(
        HomeTestimonialSection,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="سکشن",
        null=True,
        blank=True,
        help_text="اگر خالی باشد، در اولین سکشن فعال نمایش داده می‌شود.",
    )

    type = models.CharField("نوع", max_length=10, choices=TYPE_CHOICES, default="text")

    title = models.CharField("عنوان (اختیاری)", max_length=160, blank=True)
    display_name = models.CharField("نام نمایش", max_length=80, blank=True, default="مراجع")
    service = models.ForeignKey(
        ServiceItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="home_testimonials",
        verbose_name="خدمت مرتبط (اختیاری)",
    )

    text = models.TextField("متن نظر", blank=True)
    image = models.ImageField("عکس (اختیاری)", upload_to="home/testimonials/items/", blank=True, null=True)

    video_mp4 = models.FileField("ویدئوی آپلودی (MP4)", upload_to="home/testimonials/videos/", blank=True, null=True)
    video_url = models.URLField("لینک ویدئو (Embed)", blank=True, help_text="مثلاً لینک embed آپارات/یوتیوب")
    poster = models.ImageField("پوستر ویدئو (اختیاری)", upload_to="home/testimonials/posters/", blank=True, null=True)

    rating = models.PositiveSmallIntegerField("امتیاز (1 تا 5)", default=5)

    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    created_at = models.DateTimeField("ایجاد", auto_now_add=True)

    class Meta:
        ordering = ("order", "-id")
        verbose_name = "نظر صفحه اصلی"
        verbose_name_plural = "نظرات صفحه اصلی"

    def __str__(self):
        return f"{self.display_name} - {self.get_type_display()}"

    def clean(self):
        if not (self.text or self.image or self.video_mp4 or self.video_url):
            raise ValidationError("حداقل یکی از متن/عکس/ویدئو باید وارد شود.")
