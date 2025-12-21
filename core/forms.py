# core/forms.py
from datetime import date
from jalali_date.widgets import AdminJalaliDateWidget
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Profile, Appointment

User = get_user_model()


# =========================
# Helpers
# =========================
def normalize_digits(s: str) -> str:
    """تبدیل ارقام فارسی/عربی به انگلیسی + trim"""
    if not s:
        return ""
    fa = "۰۱۲۳۴۵۶۷۸۹"
    ar = "٠١٢٣٤٥٦٧٨٩"
    out = s.strip()
    for i, d in enumerate(fa):
        out = out.replace(d, str(i))
    for i, d in enumerate(ar):
        out = out.replace(d, str(i))
    return out


# =========================
# ثبت‌نام کاربر (نام کاربری = شماره موبایل، بدون ایمیل، بدون phone جدا)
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

    # username == شماره موبایل
    username = forms.CharField(
        label='شماره موبایل', required=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "id": "id_username",
            "placeholder": "مثلاً 09123456789",
            "inputmode": "numeric",
            "dir": "ltr",
        })
    )

    # فیلدهای Profile
    national_id = forms.CharField(
        label='کد ملی', max_length=10, required=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "id": "id_national_id",
            "placeholder": "۱۰ رقم",
            "inputmode": "numeric",
            "dir": "ltr",
        })
    )
    age = forms.IntegerField(
        label="سن (سال)", min_value=1, max_value=120, required=True,
        widget=forms.NumberInput(attrs={"class": "form-control", "id": "id_age", "placeholder": "مثلاً ۳۰"})
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "first_name", "last_name",
            "username",
            "national_id", "age",
            "password1", "password2",
        )

    # ——— Validators
    def clean_username(self):
        raw = self.cleaned_data.get('username') or ''
        phone = normalize_digits(raw)
        phone = phone.replace(" ", "").replace("-", "").replace("_", "")

        # موبایل ایران: 09xxxxxxxxx
        if not phone.isdigit() or len(phone) != 11 or not phone.startswith("09"):
            raise forms.ValidationError('شماره موبایل معتبر وارد کنید (مثلاً 09123456789).')

        if User.objects.filter(username__iexact=phone).exists():
            raise forms.ValidationError('این شماره موبایل قبلاً ثبت شده است.')

        return phone

    def clean_national_id(self):
        raw = self.cleaned_data.get('national_id') or ''
        nid = normalize_digits(raw).strip()

        if not nid.isdigit() or len(nid) != 10:
            raise forms.ValidationError('کد ملی باید ۱۰ رقمی و فقط عدد باشد.')

        if Profile.objects.filter(national_id=nid).exists():
            raise forms.ValidationError('این کد ملی قبلاً ثبت شده است.')

        return nid

    # ——— Save
    def save(self, commit=True):
        """
        - کاربر را می‌سازد
        - ایمیل را خالی می‌گذارد
        - پروفایل را get_or_create می‌کند
        - سن/کدملی/تلفن را روی پروفایل ذخیره می‌کند
        """
        user = super().save(commit=False)
        user.first_name = (self.cleaned_data.get('first_name') or '').strip()
        user.last_name = (self.cleaned_data.get('last_name') or '').strip()

        # ایمیل را کلاً حذف کردیم
        if hasattr(user, "email"):
            user.email = ""

        if commit:
            user.save()

        profile, _ = Profile.objects.get_or_create(user=user)
        profile.national_id = self.cleaned_data.get('national_id')
        profile.age = self.cleaned_data.get('age')

        # تلفن = همان username
        profile.phone = user.username

        if commit:
            profile.save()
        return user


# =========================
# فرم‌های ویرایش پروفایل
# =========================
class UserBasicForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام خانوادگی'}),
            'username':   forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'شماره موبایل',
                'readonly': True,
                'dir': 'ltr',
            }),
        }
        labels = {
            'first_name': 'نام',
            'last_name':  'نام خانوادگی',
            'username':   'شماره موبایل',
        }

    def clean_username(self):
        # چون readonly است، همیشه مقدار فعلی را برگردان
        return self.instance.username


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = [
            'phone', 'national_id', 'age', 'gender',
            'emergency_phone', 'address', 'medical_history', 'allergies'
        ]
        widgets = {
            # phone را readonly می‌کنیم چون باید با username یکی بماند
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '09xxxxxxxxx', 'readonly': True, 'dir': 'ltr'}),
            'national_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '۱۰ رقم', 'dir': 'ltr'}),
            'age': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 120, 'placeholder': 'مثلاً ۳۰', 'id': 'id_age'}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'emergency_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'تلفن ضروری', 'dir': 'ltr'}),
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

    def clean_phone(self):
        # چون readonly است، مقدار فعلی پروفایل را نگه دار
        return self.instance.phone


# =========================
# فرم ثبت نوبت (بدون تغییر)
# =========================
class AppointmentForm(forms.ModelForm):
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
            'appointment_date': forms.HiddenInput(attrs={'id': 'preferred_date_iso'}),
            'appointment_time': forms.HiddenInput(),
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

        if user and user.is_authenticated:
            self.fields['name'].initial = user.get_full_name() or user.username
            if hasattr(user, 'profile') and user.profile.phone:
                self.fields['phone'].initial = user.profile.phone

        for f in self.fields.values():
            if hasattr(f.widget, 'attrs'):
                f.widget.attrs.setdefault('class', 'form-control')

        time_choices = [('', 'ساعت را انتخاب کنید')]
        for hour in range(8, 13):
            for minute in (0, 30):
                t = f"{hour:02d}:{minute:02d}"
                time_choices.append((t, t))
        for hour in range(16, 22):
            for minute in (0, 30):
                t = f"{hour:02d}:{minute:02d}"
                time_choices.append((t, t))
        self.fields['preferred_time'].choices = time_choices

    def clean(self):
        cleaned = super().clean()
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
        fields = ['appointment_date', 'appointment_time', 'service_type']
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
