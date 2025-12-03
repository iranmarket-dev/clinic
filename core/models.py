# core/models.py
from datetime import datetime, date, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
import jdatetime
from django.utils.text import slugify

# =========================
# Appointment
# =========================
class Appointment(models.Model):
    CHANNEL_CHOICES = [
        ('video', 'ویزیت تصویری'),
        ('phone', 'تماس تلفنی'),
        ('whatsapp', 'واتس‌اپ'),
        ('clinic', 'حضور در کلینیک'),
    ]
    STATUS_CHOICES = [
        ('reserved', 'رزرو شده'),
        ('edited', 'ویرایش شده'),
        ('completed', 'انجام شده'),
        ('cancelled', 'لغو شده'),
    ]
    SERVICE_CHOICES = [
        ('botox', 'تزریق بوتاکس'),
        ('filler', 'تزریق فیلر و ژل'),
        ('fat_injection', 'تزریق چربی'),
        ('mesotherapy', 'مزوتراپی پوست و مو'),
        ('prp', 'تزریق پی‌آرپی'),
        ('contour', 'کانتور کامل صورت'),
        ('tumor_surgery', 'جراحی تومور و کیست پوستی'),
        ('laser_surgery', 'جراحی لیزر خال و توده پوستی'),
        ('lip_surgery', 'جراحی سانترال لب'),
        ('eyelid_surgery', 'جراحی پلک'),
        ('face_lift', 'جراحی لیفت ابرو و صورت'),
        ('co2_acne', 'درمان اسکار آکنه با لیزر CO₂'),
        ('co2_scar', 'درمان اسکار زخم و بخیه'),
        ('co2_stretch', 'درمان استریا'),
        ('co2_rejuvenation', 'جوان‌سازی با لیزر CO₂'),
        ('consultation', 'مشاوره تخصصی'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.CASCADE, related_name="appointments",
        verbose_name="کاربر",
    )
    name = models.CharField(max_length=120, verbose_name="نام و نام خانوادگی")
    phone = models.CharField(max_length=20, verbose_name="شماره تلفن")
    appointment_date = models.DateField(verbose_name="تاریخ نوبت", default=date.today)
    appointment_time = models.TimeField(verbose_name="زمان نوبت", default=time(9, 0))
    service_type = models.CharField(max_length=50, choices=SERVICE_CHOICES, default='consultation', verbose_name="نوع خدمت")
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='clinic', verbose_name="نوع ویزیت")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='reserved', verbose_name="وضعیت")
    subject = models.CharField(max_length=200, blank=True, verbose_name="موضوع")
    message = models.TextField(blank=True, verbose_name="توضیحات اضافی")
    reminder_sent = models.BooleanField(default=False, verbose_name="یادآور شب قبل ارسال شد؟")
    followup_sent = models.BooleanField(default=False, verbose_name="پیگیری روز بعد ارسال شد؟")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="آخرین بروزرسانی")

    class Meta:
        verbose_name = "نوبت"
        verbose_name_plural = "نوبت‌ها"
        ordering = ['-appointment_date', '-appointment_time']
        constraints = [
            models.UniqueConstraint(fields=['appointment_date', 'appointment_time'], name='uniq_date_time_single_patient'),
        ]
        indexes = [
            models.Index(fields=['appointment_date', 'appointment_time']),
            models.Index(fields=['status']),
            models.Index(fields=['user']),
        ]

    def __str__(self):
        return f"{self.name} - {self.get_service_type_display()} - {self.appointment_date} {self.appointment_time}"

    def get_absolute_url(self):
        return reverse('appointment_detail', kwargs={'appointment_id': self.pk})

    def clean(self):
        errors = {}
        if self.appointment_date and self.appointment_date < date.today():
            errors['appointment_date'] = 'تاریخ نوبت نمی‌تواند در گذشته باشد.'
        if self.appointment_time and self.appointment_date:
            h = self.appointment_time.hour
            weekday = self.appointment_date.weekday()
            if weekday == 4:  # پنج‌شنبه
                if not (8 <= h <= 13):
                    errors['appointment_time'] = 'پنج‌شنبه‌ها فقط بین ۸ تا ۱۳ نوبت می‌دهیم.'
            else:
                if not ((8 <= h <= 13) or (16 <= h <= 21)):
                    errors['appointment_time'] = 'ساعت نوبت باید بین ۸-۱۳ یا ۱۶-۲۱ باشد.'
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
        g = self.appointment_date
        j = jdatetime.date.fromgregorian(date=g)
        return j.strftime("%Y/%m/%d")


# =========================
# Profile
# =========================
class Profile(models.Model):
    GENDER_CHOICES = [('male', 'مرد'), ('female', 'زن')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile', verbose_name="کاربر")
    national_id = models.CharField('کد ملی', max_length=10, unique=True, blank=True, null=True)
    age = models.PositiveSmallIntegerField('سن (سال)', null=True, blank=True)
    gender = models.CharField('جنسیت', max_length=10, choices=GENDER_CHOICES, blank=True)
    phone = models.CharField('تلفن همراه', max_length=20, blank=True)
    emergency_phone = models.CharField('تلفن ضروری', max_length=20, blank=True)
    address = models.TextField('آدرس', blank=True)
    medical_history = models.TextField('سابقه پزشکی', blank=True, help_text="بیماری‌های زمینه‌ای، حساسیت‌ها، داروهای مصرفی و ...")
    allergies = models.TextField('حساسیت‌ها', blank=True)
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
            errors['national_id'] = 'کد ملی باید ۱۰ رقمی باشد.'
        if errors: raise ValidationError(errors)


# =========================
# Appointment Log
# =========================
class AppointmentLog(models.Model):
    ACTION_CHOICES = [
        ('created', 'ایجاد'),
        ('updated', 'بروزرسانی'),
        ('cancelled', 'لغو'),
        ('confirmed', 'تأیید'),
        ('completed', 'انجام شده'),
    ]
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='logs', verbose_name="نوبت")
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name="عمل")
    description = models.TextField(blank=True, verbose_name="توضیحات")
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name="تغییر دهنده")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ تغییر")

    class Meta:
        verbose_name = "لاگ نوبت"
        verbose_name_plural = "لاگ‌های نوبت"
        ordering = ['-created_at']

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
        ('reserved', 'ثبت نوبت'),
        ('edited',   'ویرایش نوبت'),
        ('cancelled','لغو نوبت'),
        ('reminder', 'یادآور شب قبل'),
        ('followup', 'پیگیری روز بعد'),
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
from django.db.models.signals import post_save  # noqa
from django.dispatch import receiver            # noqa
User = get_user_model()

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created: Profile.objects.get_or_create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'): instance.profile.save()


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
# Service Category / Item  ← جدید و «مدل‌محور»
# =========================
class ServiceCategory(models.Model):
    name = models.CharField("نام دسته", max_length=120)
    slug = models.SlugField("اسلاگ", max_length=140, unique=True)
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


class ServiceItem(models.Model):
    category = models.ForeignKey(ServiceCategory, on_delete=models.CASCADE, related_name="items", verbose_name="دسته")
    name = models.CharField("نام خدمت", max_length=140)
    slug = models.SlugField("اسلاگ", max_length=160, unique=True)
    desc = models.TextField("توضیحات", blank=True)
    image = models.ImageField("تصویر", upload_to="services/items/", blank=True, null=True)
    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "آیتم خدمت"
        verbose_name_plural = "آیتم‌های خدمت"

    def __str__(self):
        return self.name
# --- Samples for each ServiceItem ---
class ServiceSample(models.Model):
    service = models.ForeignKey("ServiceItem", related_name="samples", on_delete=models.CASCADE)
    image   = models.ImageField(upload_to="services/samples/%Y/%m/")
    alt     = models.CharField(max_length=120, blank=True)
    order   = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("order", "id")

    def __str__(self):
        return f"{self.service.name} sample #{self.pk}"
