// static/js/booking-jalali.js
(function () {
  document.addEventListener('DOMContentLoaded', function () {
    // عناصر تاریخ نوبت
    var $apptJ = $('#appointment-date-jalali');   // نمایشی جلالی
    if (!$apptJ.length) { $apptJ = $('#appointment-date'); } // پشتیبانی از ID قدیمی
    var apptISO = document.getElementById('appointment-date-iso'); // hidden ISO (اختیاری)
    var timeSelect = document.getElementById('appointment-time');
    var timeError  = document.getElementById('time_error');

    // عناصر تاریخ تولد
    var $birthJ  = $('#birth-date-jalali');  // نمایشی جلالی
    var birthISO = document.getElementById('birth-date-iso'); // hidden ISO

    // اگر ورودی type="date" قدیمی داری، تبدیل به text تا پیکر کار کند
    function forceText($inp) {
      var el = $inp && $inp.get(0);
      if (el && el.type === 'date') { try { el.type = 'text'; } catch(e) {} }
    }
    forceText($apptJ);
    forceText($birthJ);

    // ابزارک‌ها
    function setLoading() {
      if (!timeSelect) return;
      timeSelect.innerHTML = '<option value="">در حال بارگذاری…</option>';
      if (timeError) { timeError.style.display = 'none'; timeError.textContent = ''; }
    }
    function showError(msg) {
      if (!timeSelect) return;
      timeSelect.innerHTML = '<option value="">— خطا در دریافت زمان‌ها —</option>';
      if (timeError) { timeError.textContent = '↯ ' + (msg || ''); timeError.style.display = 'block'; }
    }
    function mapFaTime(t) {
      var map = {
        '08:00':'۸:۰۰ صبح','09:00':'۹:۰۰ صبح','10:00':'۱۰:۰۰ صبح','11:00':'۱۱:۰۰ صبح',
        '14:00':'۲:۰۰ بعدازظهر','15:00':'۳:۰۰ بعدازظهر','16:00':'۴:۰۰ بعدازظهر','17:00':'۵:۰۰ بعدازظهر'
      };
      return map[t] || t;
    }
    function fillTimes(times) {
      if (!timeSelect) return;
      timeSelect.innerHTML = '';
      if (!times || !times.length) {
        timeSelect.innerHTML = '<option value="">— در این تاریخ زمان خالی وجود ندارد —</option>';
        return;
      }
      var ph = document.createElement('option');
      ph.value = ''; ph.textContent = '— لطفاً زمان را انتخاب کنید —';
      timeSelect.appendChild(ph);
      times.forEach(function(t){
        var opt = document.createElement('option');
        opt.value = t; opt.textContent = mapFaTime(t);
        timeSelect.appendChild(opt);
      });
    }

    // کمکی‌های تاریخ
    function gISO(y, m, d) { return y.toString().padStart(4,'0')+'-'+m.toString().padStart(2,'0')+'-'+d.toString().padStart(2,'0'); }
    function isoToJalali(iso) {
      // iso: YYYY-MM-DD
      var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || '');
      if (!m) return '';
      var y = +m[1], mm = +m[2], dd = +m[3];
      // persianDate با آرایه میلادی کار می‌کند
      try {
        return new persianDate([y, mm, dd]).toCalendar('persian').format('YYYY/MM/DD');
      } catch(e) { return ''; }
    }

    // راه‌اندازی تقویم «نوبت»
    if ($apptJ.length) {
      $apptJ.persianDatepicker({
        format: 'YYYY/MM/DD',
        initialValue: false,
        autoClose: true,
        timePicker: { enabled: false },
        onSelect: function (unix) {
          // تبدیل به میلادی ISO
          var g = new persianDate(unix).toCalendar('gregorian').format('YYYY-MM-DD');
          if (apptISO) apptISO.value = g;

          // دریافت اسلات‌ها
          if (window.AVAIL_URL && timeSelect) {
            setLoading();
            fetch(window.AVAIL_URL + '?date=' + encodeURIComponent(g), { headers: { 'Accept':'application/json' } })
              .then(function(r){ if(!r.ok) throw new Error('HTTP '+r.status); return r.json(); })
              .then(function(data){ fillTimes(data.times || data.slots || []); })
              .catch(function(err){ showError(err.message || ''); });
          }
        }
      });

      // اگر پیش‌فرض ISO داری (مثلاً صفحه ویرایش)، نمایشی را پر کن
      if (apptISO && apptISO.value) {
        var j = isoToJalali(apptISO.value);
        if (j) { $apptJ.val(j); }
      }
    }

    // راه‌اندازی تقویم «تولد»
    if ($birthJ.length && birthISO) {
      $birthJ.persianDatepicker({
        format: 'YYYY/MM/DD',
        initialValue: false,
        autoClose: true,
        // تولد فقط تاریخ گذشته؛ امروز سقف است
        maxDate: new persianDate().valueOf(),
        timePicker: { enabled: false },
        onSelect: function (unix) {
          var g = new persianDate(unix).toCalendar('gregorian').format('YYYY-MM-DD');
          birthISO.value = g;
        }
      });

      // اگر قبلاً مقدار ISO برای تولد داری، نمایشی را پر کن
      if (birthISO.value) {
        var j = isoToJalali(birthISO.value);
        if (j) { $birthJ.val(j); }
      }
    }
  });
})();
