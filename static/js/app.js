// custom interactions

// show-hide-password.js
// اضافه کنید در static/js/app.js یا به صورت inline در انتهای قالب
document.addEventListener('DOMContentLoaded', function () {
  // تابعی که برای هر input[type="password"] یک button toggle می‌سازد
  function attachPasswordToggles() {
    // پیدا کردن همه فیلدهای پسورد در صفحه
    document.querySelectorAll('input[type="password"]').forEach(function (inp) {
      // اگر قبلاً افزوده شده، رد کن
      if (inp.dataset.pwToggleAttached) return;
      inp.dataset.pwToggleAttached = '1';

      // اطمینان از داشتن کلاس bootstrap
      inp.classList.add('form-control');

      // ساخت wrapper با کلاس input-group (Bootstrap)
      const wrapper = document.createElement('div');
      wrapper.className = 'input-group';

      // محل قرارگیری ورپر: جایگزین input با wrapper و سپس قرار دادن input داخل wrapper
      inp.parentNode.replaceChild(wrapper, inp);
      wrapper.appendChild(inp);

      // ساخت دکمه toggle
      const btn = document.createElement('button');
      btn.type = 'button';
      // کلاس‌های ظاهری؛ به دلخواه تغییر بده
      btn.className = 'btn btn-outline-secondary';
      btn.setAttribute('aria-label', 'نمایش/مخفی کردن رمز عبور');
      btn.innerHTML = '<i class="bi bi-eye"></i>';

      // برای دسترسی صفحه کلید: tabindex
      btn.tabIndex = 0;

      // تابع تغییر حالت
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        if (inp.type === 'password') {
          inp.type = 'text';
          btn.innerHTML = '<i class="bi bi-eye-slash"></i>';
        } else {
          inp.type = 'password';
          btn.innerHTML = '<i class="bi bi-eye"></i>';
        }
        // قرار دادن فوکوس مجدد روی فیلد تا تجربه کاربری بهتر بشه
        inp.focus();
      });

      // در RTL ظاهر دکمه سمت چپ باید باشه — Bootstrap در حالت rtl خودش مدیریت می‌کنه.
      // اضافه کردن دکمه به wrapper
      wrapper.appendChild(btn);

      // اگر می‌خوای آیکون بسته‌تر باشه هنگام تایپ اتوماتیک show password
      inp.addEventListener('input', function () {
        // می‌توانیم دکمه را فعال/غیرفعال کنیم، این خط اختیاری است:
        btn.style.visibility = inp.value ? 'visible' : 'visible';
      });
    });
  }

  // اجرا
  attachPasswordToggles();

  // اگر ممکنه فرم‌ها بصورت داینامیک اضافه شوند (AJAX) می‌توانیم MutationObserver اضافه کنیم:
  const observer = new MutationObserver(function () {
    attachPasswordToggles();
  });
  observer.observe(document.body, { childList: true, subtree: true });
});




