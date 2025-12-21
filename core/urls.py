# core/urls.py
from django.urls import path
from . import views


urlpatterns = [
    # خانه
    path("", views.home, name="home"),

    # صفحات ثابت
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("rules/", views.rules, name="rules"),

    # گالری + وبلاگ
    path("gallery/", views.gallery, name="gallery"),
    path("blog/", views.blog_list, name="blog_list"),
    path("blog/<slug:slug>/", views.blog_detail, name="blog_detail"),

    # جستجو
    path("search/", views.search, name="search"),

    # رزرو
    path("booking/", views.booking_page, name="booking_page"),
    path("booking/timeslots/", views.timeslots_partial, name="timeslots_partial"),
    path("booking/submit/", views.submit_booking, name="submit_booking"),

    # نوبت‌ها/حساب
    path("appointments/", views.account_appointments, name="account_appointments"),
    path("appointments/cancel/<int:appointment_id>/", views.cancel_appointment, name="cancel_appointment"),
    path("account/", views.account, name="account"),
    path("account/profile/", views.account_profile, name="account_profile"),
    path("account/security/", views.account_security, name="account_security"),
    path("account/billing/", views.account_billing, name="account_billing"),
    path("account/files/", views.account_files, name="account_files"),

    # احراز هویت
    path("signup/", views.signup, name="signup"),
    path("accounts/login/", views.custom_login, name="login"),

    # =========================
    # خدمات (مدل‌محور)
    # =========================

    # ✅ قدیمی: آیتم مستقل (حتماً باید بالاتر باشد تا با category_slug="item" اشتباه نشود)
    path("services/item/<slug:item_slug>/", views.service_item_detail, name="service_item_detail"),

    # ✅ جدید: آیتم زیر دسته (ساختار بهتر برای سئو و UX)
    path(
        "services/<slug:category_slug>/<slug:item_slug>/",
        views.service_item_detail_in_category,
        name="service_item_detail_in_category",
    ),

    # ✅ دسته
    path("services/<slug:category_slug>/", views.service_category_detail, name="service_category_detail"),

    # تجهیزات
    path("equipment/", views.equipment, name="equipment"),
    path("equipment/<slug:slug>/", views.equipment_detail, name="equipment_detail"),

    # APIهای کوچک
    path("api/check-username/", views.check_username, name="check_username"),
    path("api/check-national-id/", views.check_national_id, name="check_national_id"),
]
