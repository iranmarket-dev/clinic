# forms.py
from datetime import date
from jalali_date.widgets import AdminJalaliDateWidget
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Profile, Appointment

User = get_user_model()


# =========================
# ثبت‌نام کاربر (بدون تاریخ تولد؛ فقط «سن»)
# =========================
class SignupForm(UserCreationForm):
    # فیلدهای User
    first_name = forms.CharField(
        label='نام', max_length=30, required=True,
        widget=forms.TextInput(attrs={"class": "form-control", "id": "id_first_name", "placeholder": "مثلاً حامد"})
    )
    last_name = forms.CharField(
        label='نام خانوادگی', max_length=30, required=True,
        widget=forms.TextInput(attrs={"class": "form-control", "id": "id_last_name", "placeholder": "مثلاً رضایی"})
    )
    email = forms.EmailField(
        label='ایمیل', required=True,
        widget=forms.EmailInput(attrs={"class": "form-control", "id": "id_email", "placeholder": "you@example.com"})
    )
    username = forms.CharField(
        label='نام کاربری', required=True,
        widget=forms.TextInput(attrs={"class": "form-control", "id": "id_username", "placeholder": "نام کاربری دلخواه"})
    )

    # فیلدهای Profile
    phone = forms.CharField(
        label='تلفن', max_length=20, required=True,
        widget=forms.TextInput(attrs={"class": "form-control", "id": "id_phone", "placeholder": "09xxxxxxxxx"})
    )
    national_id = forms.CharField(
        label='کد ملی', max_length=10, required=True,
        widget=forms.TextInput(attrs={"class": "form-control", "id": "id_national_id", "placeholder": "۱۰ رقم"})
    )
    age = forms.IntegerField(
        label="سن (سال)", min_value=1, max_value=120, required=True,
        widget=forms.NumberInput(attrs={"class": "form-control", "id": "id_age", "placeholder": "مثلاً ۳۰"})
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "first_name", "last_name",
            "username", "email",
            "phone", "national_id", "age",
            "password1", "password2",
        )

    # ——— Validators
    def clean_phone(self):
        p = (self.cleaned_data.get('phone') or '').strip()
        digits = ''.join(ch for ch in p if ch.isdigit())
        if len(digits) < 10:
            raise forms.ValidationError('شماره تلفن نامعتبر است.')
        return p

    def clean_national_id(self):
        nid = (self.cleaned_data.get('national_id') or '').strip()
        if not nid.isdigit() or len(nid) != 10:
            raise forms.ValidationError('کد ملی باید ۱۰ رقمی و فقط عدد باشد.')
        return nid

    # ——— Save
    def save(self, commit=True):
        """
        - کاربر را می‌سازد
        - پروفایل را get_or_create می‌کند
        - سن/کدملی/تلفن را مستقیم روی پروفایل ذخیره می‌کند
        """
        user = super().save(commit=False)
        user.first_name = (self.cleaned_data.get('first_name') or '').strip()
        user.last_name = (self.cleaned_data.get('last_name') or '').strip()
        user.email = (self.cleaned_data.get('email') or '').strip()
        if commit:
            user.save()

        profile, _ = Profile.objects.get_or_create(user=user)
        profile.national_id = self.cleaned_data.get('national_id')
        profile.phone = self.cleaned_data.get('phone')
        profile.age = self.cleaned_data.get('age')
        if commit:
            profile.save()
        return user


# =========================
# فرم‌های ویرایش پروفایل
# =========================
class UserBasicForm(forms.ModelForm):
    class Meta:
        model = User
        # قبلاً: ['first_name', 'last_name', 'email']
        fields = ['first_name', 'last_name', 'username', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام خانوادگی'}),
            # اگر نمی‌خواهی قابل ویرایش باشد، readonly بگذار:
            'username':   forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام کاربری', 'readonly': True}),
            'email':      forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
        }
        labels = {
            'first_name': 'نام',
            'last_name':  'نام خانوادگی',
            'username':   'نام کاربری',
            'email':      'ایمیل',
        }

    # اگر خواستی نام‌کاربری «قابل ویرایش» باشد، readonly را بردار
    # و این ولیدیشن را اضافه کن تا یکتا بودن رعایت شود:
    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        # اگر readonly گذاشتی، همین مقدار فعلی را برگردان:
        if self.fields['username'].widget.attrs.get('readonly'):
            return self.instance.username
        # در حالت قابل ویرایش:
        if User.objects.exclude(pk=self.instance.pk).filter(username__iexact=username).exists():
            raise forms.ValidationError('این نام‌کاربری قبلاً ثبت شده است.')
        return username


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        # ⛔ birthdate کاملاً حذف شده؛ ✅ age اضافه شد
        fields = [
            'phone', 'national_id', 'age', 'gender',
            'emergency_phone', 'address', 'medical_history', 'allergies'
        ]
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '09xxxxxxxxx'}),
            'national_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '۱۰ رقم'}),
            'age': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 120, 'placeholder': 'مثلاً ۳۰', 'id': 'id_age'}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'emergency_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'تلفن ضروری'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'آدرس کامل'}),
            'medical_history': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'سابقه بیماری‌ها، داروهای مصرفی و ...'}),
            'allergies': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'حساسیت‌های دارویی، غذایی و ...'}),
        }
        labels = {
            'phone': 'تلفن همراه',
            'national_id': 'کد ملی',
            'age': 'سن (سال)',
            'gender': 'جنسیت',
            'emergency_phone': 'تلفن ضروری',
            'address': 'آدرس',
            'medical_history': 'سابقه پزشکی',
            'allergies': 'حساسیت‌ها',
        }


# =========================
# فرم ثبت نوبت (سازگار با قالب موجود)
# =========================
class AppointmentForm(forms.ModelForm):
    # فیلدهای کمکی برای UI (تاریخ شمسی و انتخاب ساعت نمایش)
    preferred_date = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'type': 'text',
            'class': 'form-control',
            'placeholder': 'تاریخ را انتخاب کنید',
            'id': 'preferred_date'
        }),
        label='تاریخ نوبت'
    )

    preferred_time = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={'class': 'form-control', 'id': 'preferred_time'}),
        label='زمان نوبت'
    )

    class Meta:
        model = Appointment
        fields = [
            'name', 'phone',
            'appointment_date', 'appointment_time',
            'service_type', 'channel', 'subject', 'message',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام و نام خانوادگی'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'شماره تلفن'}),
            'appointment_date': forms.HiddenInput(attrs={'id': 'preferred_date_iso'}),  # مقدار ISO (yyyy-mm-dd) اینجا نوشته می‌شود
            'appointment_time': forms.HiddenInput(),  # از preferred_time ست می‌کنیم
            'service_type': forms.Select(attrs={'class': 'form-control'}),
            'channel': forms.Select(attrs={'class': 'form-control'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'موضوع نوبت'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'توضیحات اضافی', 'rows': 4}),
        }
        labels = {
            'name': 'نام و نام خانوادگی',
            'phone': 'شماره تلفن',
            'service_type': 'نوع خدمت',
            'channel': 'نوع ویزیت',
            'subject': 'موضوع',
            'message': 'توضیحات',
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        # پرکردن خودکار نام/تلفن از پروفایل
        if user and user.is_authenticated:
            self.fields['name'].initial = user.get_full_name() or user.username
            if hasattr(user, 'profile') and user.profile.phone:
                self.fields['phone'].initial = user.profile.phone

        # کلاس‌های کنترل
        for f in self.fields.values():
            if hasattr(f.widget, 'attrs'):
                f.widget.attrs.setdefault('class', 'form-control')

        # ساخت choices ساعت‌ها
        time_choices = [('', 'ساعت را انتخاب کنید')]
        # صبح (8-13)
        for hour in range(8, 13):
            for minute in (0, 30):
                t = f"{hour:02d}:{minute:02d}"
                time_choices.append((t, t))
        # عصر (16-21)
        for hour in range(16, 22):
            for minute in (0, 30):
                t = f"{hour:02d}:{minute:02d}"
                time_choices.append((t, t))
        self.fields['preferred_time'].choices = time_choices

    def clean(self):
        cleaned = super().clean()
        # اگر preferred_time انتخاب شده ولی appointment_time مخفی خالی‌ست، انتقال بده
        if cleaned.get('preferred_time') and not cleaned.get('appointment_time'):
            cleaned['appointment_time'] = cleaned['preferred_time']
            self.data = self.data.copy()
            self.data['appointment_time'] = cleaned['preferred_time']
        return cleaned

    def save(self, user=None, commit=True):
        obj = super().save(commit=False)
        if user:
            obj.user = user
        if commit:
            obj.save()
        return obj

class AppointmentEditForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['appointment_date', 'appointment_time', 'service_type']  # فقط این‌ها
        widgets = {
            'appointment_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'appointment_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'service_type':    forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {
            'appointment_date': 'تاریخ نوبت',
            'appointment_time': 'ساعت نوبت',
            'service_type': 'نوع ویزیت',
        }