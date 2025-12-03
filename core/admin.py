# core/admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone

from .models import (
    Appointment, Profile, AppointmentLog, Holiday, SmsTemplate,
    Equipment, Teaser, ServiceCategory, ServiceItem, ServiceSample
)
from .sms_utils import render_template, send_sms


# =======================
# Appointment
# =======================
@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'phone', 'service_type', 'appointment_date',
        'appointment_time', 'channel', 'status', 'created_at',
    )
    search_fields = (
        'name', 'phone', 'subject', 'message',
        'user__username', 'user__first_name', 'user__last_name',
    )
    list_filter = ('channel', 'status', 'service_type', 'appointment_date', 'created_at')
    date_hierarchy = 'appointment_date'
    ordering = ('-appointment_date', '-appointment_time')
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 20

    fieldsets = (
        ('اطلاعات پایه', {'fields': ('user', 'name', 'phone')}),
        ('زمان نوبت', {'fields': ('appointment_date', 'appointment_time')}),
        ('اطلاعات خدمت', {'fields': ('service_type', 'channel', 'status')}),
        ('توضیحات', {'fields': ('subject', 'message'), 'classes': ('collapse',)}),
        ('سیستمی', {'fields': ('reminder_sent', 'followup_sent', 'created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    def save_model(self, request, obj: Appointment, form, change):
        is_new = obj.pk is None
        super().save_model(request, obj, form, change)

        key = 'cancelled' if obj.status == 'cancelled' else ('reserved' if is_new else 'edited')
        ctx = {
            "name": obj.name,
            "date": obj.jalali_date(),
            "time": obj.appointment_time.strftime("%H:%M"),
            "service": obj.get_service_type_display(),
        }
        send_sms(obj.phone, render_template(key, ctx))

        AppointmentLog.objects.create(
            appointment=obj,
            action=('cancelled' if obj.status == 'cancelled' else ('created' if is_new else 'updated')),
            description='ثبت/ویرایش از Admin',
            changed_by=request.user,
        )

    def delete_model(self, request, obj):
        ctx = {
            "name": obj.name,
            "date": obj.jalali_date(),
            "time": obj.appointment_time.strftime("%H:%M"),
            "service": obj.get_service_type_display(),
        }
        send_sms(obj.phone, render_template('cancelled', ctx))
        super().delete_model(request, obj)


# =======================
# Profile
# =======================
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'national_id', 'phone', 'age', 'gender', 'created_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'national_id', 'phone')
    list_filter = ('gender', 'created_at')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 20

    fieldsets = (
        ('اطلاعات کاربر', {'fields': ('user',)}),
        ('اطلاعات هویتی', {'fields': ('national_id', 'age', 'gender')}),
        ('اطلاعات تماس', {'fields': ('phone', 'emergency_phone', 'address')}),
        ('اطلاعات پزشکی', {'fields': ('medical_history', 'allergies'), 'classes': ('collapse',)}),
        ('سیستمی', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


# =======================
# Appointment Log
# =======================
@admin.register(AppointmentLog)
class AppointmentLogAdmin(admin.ModelAdmin):
    list_display = ('appointment', 'action', 'changed_by', 'created_at')
    search_fields = ('appointment__name', 'appointment__phone', 'description', 'changed_by__username')
    list_filter = ('action', 'created_at')
    readonly_fields = ('created_at',)
    date_hierarchy = 'created_at'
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
    list_display = ("key", )
    search_fields = ("key", )
    fieldsets = (
        (None, {"fields": ("key", "text")}),
        ("راهنما", {
            "fields": (),
            "description": "از {name} {date} {time} {service} در متن استفاده کنید."
        }),
    )


# =======================
# Equipment
# =======================
@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "is_active", "order")
    list_editable = ("is_active", "order")
    search_fields = ("name", "desc", "specs")  # 👈 اضافه شد
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("order", "id")

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html(
                    '<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">',
                    obj.image.url
                )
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
                return format_html(
                    '<img src="{}" style="height:44px;border-radius:8px;object-fit:cover;">',
                    obj.poster.url
                )
        except Exception:
            pass
        return "-"
    thumb.short_description = "پوستر"

    def has_video_flag(self, obj):
        return "✅" if obj.has_video else "—"
    has_video_flag.short_description = "ویدیو"


# =======================
# Service (Category + Item + Samples)
# =======================
class ServiceItemInline(admin.TabularInline):
    model = ServiceItem
    extra = 0
    fields = ("thumb", "name", "slug", "is_active", "order")
    readonly_fields = ("thumb",)

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html(
                    '<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">',
                    obj.image.url
                )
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
                return format_html(
                    '<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">',
                    obj.cover.url
                )
        except Exception:
            pass
        return "-"
    thumb.short_description = "کاور"


class ServiceSampleInline(admin.TabularInline):
    model = ServiceSample
    extra = 1
    fields = ("thumb", "image", "alt", "is_active", "order")
    readonly_fields = ("thumb",)

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html(
                    '<img src="{}" style="height:50px;border-radius:6px;object-fit:cover;">',
                    obj.image.url
                )
        except Exception:
            pass
        return "-"
    thumb.short_description = "پیش‌نمایش"


@admin.register(ServiceItem)
class ServiceItemAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "category", "is_active", "order")
    list_filter = ("category", "is_active")
    list_editable = ("is_active", "order")
    search_fields = ("name", "desc")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("order", "id")
    inlines = [ServiceSampleInline]

    def thumb(self, obj):
        try:
            if obj.image and obj.image.url:
                return format_html(
                    '<img src="{}" style="height:40px;border-radius:6px;object-fit:cover;">',
                    obj.image.url
                )
        except Exception:
            pass
        return "-"
    thumb.short_description = "تصویر"
