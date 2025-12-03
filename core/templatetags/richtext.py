# core/templatetags/richtext.py
from django import template
from django.utils.safestring import mark_safe
import markdown as md
import bleach

register = template.Library()

# فقط تگ‌ها و صفات امن اجازه داده می‌شن
ALLOWED_TAGS = [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a',
    'blockquote', 'h3', 'h4', 'h5', 'h6', 'hr', 'code', 'pre'
]
ALLOWED_ATTRS = {'a': ['href', 'title', 'target', 'rel']}
ALLOWED_PROTOCOLS = ['http', 'https', 'mailto']

@register.filter(name='md')
def markdown_safe(value):
    """تبدیل متن Markdown به HTML امن و تمیز"""
    if not value:
        return ''
    # تبدیل مارک‌داون به HTML
    html = md.markdown(
        value,
        extensions=['extra', 'sane_lists', 'smarty'],
        output_format='html5'
    )
    # پاکسازی HTML خروجی
    clean = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=True
    )
    # لینک‌ها را امن‌تر کن
    clean = bleach.linkify(clean, callbacks=[], skip_tags=None, parse_email=False)
    return mark_safe(clean)
