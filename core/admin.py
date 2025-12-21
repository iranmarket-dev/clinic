# core/admin.py
from django import forms
from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Appointment,
    AppointmentLog,
    BlogPost,
    Equipment,
    HeroSlide,
    Holiday,
    HomeTestimonial,
    HomeTestimonialSection,
    Profile,
    ServiceBlock,
    ServiceCategory,
    ServiceFAQ,
    ServiceItem,
    ServiceReview,
    ServiceSample,
    ServiceStat,
    ServiceTheme,
    SmsTemplate,
    Teaser,
)
from .sms_utils import render_template, send_sms


# =======================
# Appointment
# =======================
@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "phone",
        "service_type",
        "appointment_date",
        "appointment_time",
        "channel",
        "status",
        "created_at",
    )
    search_fields = (
        "name",
        "phone",
        "subject",
        "message",
        "user__username",
        "user__first_name",
        "user__last_name",
    )
    list_filter = ("channel", "status", "service_type", "appointment_date", "created_at")
    date_hierarchy = "appointment_date"
    ordering = ("-appointment_date", "-appointment_time")
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 20

    fieldsets = (
        ("اطلاعات پایه", {"fields": ("user", "name", "phone")}),
        ("زمان نوبت", {"fields": ("appointment_date", "appointment_time")}),
        ("اطلاعات خدمت", {"fields": ("service_type", "channel", "status")}),
        ("توضیحات", {"fields": ("subject", "message"), "classes": ("collapse",)}),
        ("سیستمی", {"fields": ("reminder_sent", "followup_sent", "created_at", "updated_at"), "classes": ("collapse",)}),
    )

    def save_model(self, request, obj: Appointment, form, change):
        is_new = obj.pk is None
        super().save_model(request, obj, form, change)

        # SMS + Log (امن و بدون کرش)
        try:
            key = "cancelled" if obj.status == "cancelled" else ("reserved" if is_new else "edited")
            if obj.phone:
                ctx = {
                    "name": obj.name,
                    "date": obj.jalali_date(),
                    "time": obj.appointment_time.strftime("%H:%M"),
                    "service": obj.get_service_type_display(),
                }
                send_sms(obj.phone, render_template(key, ctx))
        except Exception:
            pass

        AppointmentLog.objects.create(
            appointment=obj,
            action=("cancelled" if obj.status == "cancelled" else ("created" if is_new else "updated")),
            description="ثبت/ویرایش از Admin",
            changed_by=request.user,
        )

    def delete_model(self, request, obj):
        try:
            if obj.phone:
                ctx = {
                    "name": obj.name,
                    "date": obj.jalali_date(),
                    "time": obj.appointment_time.strftime("%H:%M"),
                    "service": obj.get_service_type_display(),
                }
                send_sms(obj.phone, render_template("cancelled", ctx))
        except Exception:
            pass
        super().delete_model(request, obj)


# =======================
# Profile
# =======================
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "national_id", "phone", "age", "gender", "created_at")
    search_fields = ("user__username", "user__first_name", "user__last_name", "national_id", "phone")
    list_filter = ("gender", "created_at")
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 20

    fieldsets = (
        ("اطلاعات کاربر", {"fields": ("user",)}),
        ("اطلاعات هویتی", {"fields": ("national_id", "age", "gender")}),
        ("اطلاعات تماس", {"fields": ("phone", "emergency_phone", "address")}),
        ("اطلاعات پزشکی", {"fields": ("medical_history", "allergies"), "classes": ("collapse",)}),
        ("سیستمی", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )


# =======================
# Appointment Log
# =======================
@admin.register(AppointmentLog)
class AppointmentLogAdmin(admin.ModelAdmin):
    list_display = ("appointment", "action", "changed_by", "created_at")
    search_fields = ("appointment__name", "appointment__phone", "description", "changed_by__username")
    list_filter = ("action", "created_at")
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"
    list_per_page = 20


# =======================
# Holiday
# =======================
@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("date", "title")
    ordering = ("date",)
    search_fields = ("title",)


# =======================
# SMS Template
# =======================
@admin.register(SmsTemplate)
class SmsTemplateAdmin(admin.ModelAdmin):
    list_display = ("key",)
    search_fields = ("key",)
    fieldsets = (
        (None, {"fields": ("key", "text")}),
        ("راهنما", {"fields": (), "description": "از {name} {date} {time} {service} در متن استفاده کنید."}),
    )


# =======================
# Equipment
# =======================
@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "is_active", "order")
    list_editable = ("is_active", "order")
    search_fields = ("name", "desc", "specs")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("order", "id")

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html('<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">', obj.image.url)
        except Exception:
            pass
        return "-"
    thumb.short_description = "تصویر"


# =======================
# Teaser
# =======================
@admin.register(Teaser)
class TeaserAdmin(admin.ModelAdmin):
    list_display = ("thumb", "title", "is_active", "order", "has_video_flag")
    list_editable = ("is_active", "order")
    search_fields = ("title", "subtitle", "cta_text")
    ordering = ("order", "id")

    def thumb(self, obj):
        try:
            if obj.poster and obj.poster.url:
                return format_html('<img src="{}" style="height:44px;border-radius:8px;object-fit:cover;">', obj.poster.url)
        except Exception:
            pass
        return "-"
    thumb.short_description = "پوستر"

    def has_video_flag(self, obj):
        return "✅" if obj.has_video else "—"
    has_video_flag.short_description = "ویدیو"


# =======================
# Service (Category + Item + Stats + FAQ + Blocks + Samples)
# =======================
class ServiceItemInline(admin.TabularInline):
    model = ServiceItem
    extra = 0
    fields = ("thumb", "name", "slug", "is_active", "order")
    readonly_fields = ("thumb",)
    ordering = ("order", "id")

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html('<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">', obj.image.url)
        except Exception:
            pass
        return "-"
    thumb.short_description = "تصویر"


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "slug", "is_active", "order")
    list_editable = ("is_active", "order")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("order", "id")
    inlines = [ServiceItemInline]

    def thumb(self, obj):
        try:
            if obj.cover and obj.cover.url:
                return format_html('<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">', obj.cover.url)
        except Exception:
            pass
        return "-"
    thumb.short_description = "کاور"


class ServiceStatInline(admin.TabularInline):
    model = ServiceStat
    extra = 0
    fields = ("label", "value", "icon", "is_active", "order")
    ordering = ("order", "id")


class ServiceFAQInline(admin.TabularInline):
    model = ServiceFAQ
    extra = 0
    fields = ("question", "answer", "is_active", "order")
    ordering = ("order", "id")


class ServiceSampleInline(admin.TabularInline):
    model = ServiceSample
    extra = 1
    fields = ("thumb", "title", "image", "video_url", "video_mp4", "alt", "is_active", "order")
    readonly_fields = ("thumb",)
    ordering = ("order", "id")

    def thumb(self, obj):
        if obj and getattr(obj, "image", None):
            try:
                return format_html('<img src="{}" style="height:60px;width:auto;border-radius:10px;object-fit:cover;" />', obj.image.url)
            except Exception:
                return "-"
        if obj and (getattr(obj, "video_url", "") or getattr(obj, "video_mp4", None)):
            return "🎬"
        return "-"
    thumb.short_description = "پیش‌نمایش"


class ServiceBlockInline(admin.TabularInline):
    model = ServiceBlock
    extra = 0
    # ⚠️ related_services (ManyToMany) در Inline خوب مدیریت نمی‌شود -> از inline حذف شد
    fields = (
        "order",
        "type",
        "title",
        "text",
        "image",
        "caption",
        "cta_text",
        "cta_button_text",
        "is_active",
    )
    ordering = ("order", "id")


@admin.register(ServiceBlock)
class ServiceBlockAdmin(admin.ModelAdmin):
    list_display = ("service", "type", "title", "is_active", "order")
    list_filter = ("type", "is_active")
    search_fields = ("service__name", "title", "text", "cta_text")
    ordering = ("service", "order", "id")
    autocomplete_fields = ("service", "related_services")


@admin.register(ServiceItem)
class ServiceItemAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "category", "is_active", "order")
    list_filter = ("category", "is_active")
    list_editable = ("is_active", "order")
    search_fields = (
        "name",
        "intro",
        "top_text",
        "desc",
        "meta_title",
        "meta_description",
        "price_info",
        "durability_info",
        "downtime_info",
        "goal_info",
        "sessions_info",
    )
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("order", "id")

    inlines = [ServiceStatInline, ServiceFAQInline, ServiceBlockInline, ServiceSampleInline]

    fieldsets = (
        ("اطلاعات پایه", {"fields": ("category", "name", "slug", "intro", "is_active", "order")}),
        ("بالای صفحه", {"fields": ("top_text", "top_points")}),
        ("رسانه", {"fields": ("video_mp4", "video_url", "video_poster", "image")}),
        ("بنر مشاوره / CTA", {"fields": ("cta_text", "cta_button_text", "cta_button_url"), "classes": ("collapse",)}),
        ("ادامه توضیحات + عکس وسط متن", {"fields": ("desc", "mid_image", "mid_image_caption")}),
        ("سئو (اختیاری)", {"fields": ("meta_title", "meta_description"), "classes": ("collapse",)}),
        ("فیلدهای قدیمی (سازگاری)", {"fields": ("price_info", "durability_info", "downtime_info", "goal_info", "sessions_info"), "classes": ("collapse",)}),
    )

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html('<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">', obj.image.url)
        except Exception:
            pass
        return "-"
    thumb.short_description = "تصویر"


@admin.register(ServiceStat)
class ServiceStatAdmin(admin.ModelAdmin):
    list_display = ("service", "label", "value", "is_active", "order")
    list_filter = ("is_active",)
    search_fields = ("service__name", "label", "value")
    ordering = ("service", "order", "id")
    autocomplete_fields = ("service",)


@admin.register(ServiceFAQ)
class ServiceFAQAdmin(admin.ModelAdmin):
    list_display = ("service", "question", "is_active", "order")
    list_filter = ("is_active",)
    search_fields = ("service__name", "question", "answer")
    ordering = ("service", "order", "id")
    autocomplete_fields = ("service",)


class ServiceThemeAdminForm(forms.ModelForm):
    class Meta:
        model = ServiceTheme
        fields = "__all__"
        widgets = {
            "primary": forms.TextInput(attrs={"type": "color"}),
            "text": forms.TextInput(attrs={"type": "color"}),
            "muted": forms.TextInput(attrs={"type": "color"}),
            "surface": forms.TextInput(attrs={"type": "color"}),
            "border": forms.TextInput(attrs={"type": "color"}),
            "cta_bg": forms.TextInput(attrs={"type": "color"}),
            "cta_text": forms.TextInput(attrs={"type": "color"}),
            "cta_btn_bg": forms.TextInput(attrs={"type": "color"}),
            "cta_btn_text": forms.TextInput(attrs={"type": "color"}),
            "info_bg": forms.TextInput(attrs={"type": "color"}),
            "info_title": forms.TextInput(attrs={"type": "color"}),
            "info_value": forms.TextInput(attrs={"type": "color"}),
        }


@admin.register(ServiceTheme)
class ServiceThemeAdmin(admin.ModelAdmin):
    form = ServiceThemeAdminForm
    list_display = ("title", "is_active", "updated_at")
    list_editable = ("is_active",)
    ordering = ("-is_active", "-updated_at")
    fieldsets = (
        ("عمومی", {"fields": ("title", "is_active")}),
        ("رنگ‌های عمومی", {"fields": ("primary", "text", "muted", "surface", "border")}),
        ("CTA", {"fields": ("cta_bg", "cta_text", "cta_btn_bg", "cta_btn_text")}),
        ("باکس‌های اطلاعات", {"fields": ("info_bg", "info_title", "info_value")}),
    )


@admin.register(HeroSlide)
class HeroSlideAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "order", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("title", "subtitle", "bottom_box_title")


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ("title", "is_published", "published_at", "updated_at")
    list_filter = ("is_published",)
    search_fields = ("title", "excerpt", "body")
    prepopulated_fields = {"slug": ("title",)}
    ordering = ("-published_at", "-id")


@admin.register(ServiceReview)
class ServiceReviewAdmin(admin.ModelAdmin):
    list_display = ("service", "name", "rating", "is_approved", "created_at")
    list_filter = ("is_approved", "rating", "service")
    search_fields = ("name", "text", "service__name")
    ordering = ("-created_at", "-id")


# =========================
# Home Testimonials Admin
# =========================
class HomeTestimonialInline(admin.StackedInline):
    model = HomeTestimonial
    extra = 0
    ordering = ("order", "-id")
    fields = (
        "order",
        "is_active",
        "type",
        "display_name",
        "title",
        "service",
        "rating",
        "text",
        "image",
        "video_mp4",
        "video_url",
        "poster",
    )
    autocomplete_fields = ("service",)
    show_change_link = True


@admin.register(HomeTestimonialSection)
class HomeTestimonialSectionAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "order", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("title", "subtitle")
    ordering = ("order", "-id")
    inlines = [HomeTestimonialInline]


@admin.register(HomeTestimonial)
class HomeTestimonialAdmin(admin.ModelAdmin):
    list_display = ("display_name", "type", "service", "rating", "is_active", "order", "created_at")
    list_filter = ("type", "is_active", "rating")
    search_fields = ("display_name", "title", "text")
    ordering = ("order", "-id")
    autocomplete_fields = ("service", "section")
    fieldsets = (
        ("عمومی", {"fields": ("section", "type", "order", "is_active")}),
        ("متادیتا", {"fields": ("display_name", "title", "service", "rating")}),
        ("محتوا", {"fields": ("text", "image")}),
        ("ویدئو", {"fields": ("video_mp4", "video_url", "poster")}),
    )
