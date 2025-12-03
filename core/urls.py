# core/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # رزرو
    path('booking/', views.booking_page, name='booking_page'),
    path('booking/timeslots/', views.timeslots_partial, name='timeslots_partial'),
    path('booking/submit/', views.submit_booking, name='submit_booking'),

    # نوبت‌ها/حساب
    path('appointments/cancel/<int:appointment_id>/', views.cancel_appointment, name='cancel_appointment'),
    path('appointments/', views.account_appointments, name='account_appointments'),
    path('account/profile/', views.account_profile, name='account_profile'),
    path('account/billing/', views.account_billing, name='account_billing'),
    path('account/files/', views.account_files, name='account_files'),
    path('account/security/', views.account_security, name='account_security'),
    path('account/', views.account, name='account'),

    # احراز هویت
    path('signup/', views.signup, name='signup'),
    path('accounts/login/', views.custom_login, name='login'),

    # سایت
    path('services/<slug:category>/', views.service_detail, name='service_detail'),
    path('services/item/<slug:slug>/', views.service_item_detail, name='service_item_detail'),
    path('equipment/', views.equipment, name='equipment'),
    
    path('equipment/<str:slug>/', views.equipment_detail, name='equipment_detail'),
    path('', views.home, name='home'),

    # APIهای کوچک
    path('api/check-username/', views.check_username, name='check_username'),
    path('api/check-national-id/', views.check_national_id, name='check_national_id'),
]
