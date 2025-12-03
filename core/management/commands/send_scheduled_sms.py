from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import Appointment
from core.sms_utils import render_template, send_sms

class Command(BaseCommand):
    help = "ارسال پیامک‌های زمان‌بندی‌شده: یادآوری شب قبل (۲۱:۰۰) و پیگیری روز بعد (۱۲:۰۰)."

    def handle(self, *args, **options):
        tznow = timezone.now()
        today = tznow.date()

        # یادآوری برای فردا (فقط reserved, edited)
        tomorrow = today + timedelta(days=1)
        qs_remind = Appointment.objects.filter(
            appointment_date=tomorrow,
            status__in=["reserved", "edited"],
            reminder_sent=False
        )
        sent_remind = 0
        for appt in qs_remind:
            ctx = {"name": appt.name, "date": appt.jalali_date(),
                   "time": appt.appointment_time.strftime("%H:%M"),
                   "service": appt.get_service_type_display()}
            res = send_sms(appt.phone, render_template('reminder', ctx))
            if res.get("ok"):
                appt.reminder_sent = True
                appt.save(update_fields=["reminder_sent"])
                sent_remind += 1

        # پیگیری برای دیروز (reserved, edited, completed)
        yesterday = today - timedelta(days=1)
        qs_follow = Appointment.objects.filter(
            appointment_date=yesterday,
            status__in=["reserved", "edited", "completed"],
            followup_sent=False
        )
        sent_follow = 0
        for appt in qs_follow:
            ctx = {"name": appt.name, "date": appt.jalali_date(),
                   "time": appt.appointment_time.strftime("%H:%M"),
                   "service": appt.get_service_type_display()}
            res = send_sms(appt.phone, render_template('followup', ctx))
            if res.get("ok"):
                appt.followup_sent = True
                appt.save(update_fields=["followup_sent"])
                sent_follow += 1

        self.stdout.write(self.style.SUCCESS(
            f"reminders: {sent_remind} sent | followups: {sent_follow} sent"
        ))
