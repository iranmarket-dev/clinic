import re
from django.core.exceptions import ValidationError

class ClinicPasswordValidator:
    """
    حداقل یک حرف، یک عدد، و یک کاراکتر از @#$%&
    """
    def validate(self, password, user=None):
        if not re.search(r"[A-Za-z]", password):
            raise ValidationError("رمز باید حداقل یک حرف داشته باشد.")
        if not re.search(r"\d", password):
            raise ValidationError("رمز باید حداقل یک عدد داشته باشد.")
        if not re.search(r"[@#$%&]", password):
            raise ValidationError("رمز باید حداقل یک کاراکتر از @#$%& داشته باشد.")

    def get_help_text(self):
        return "رمز باید شامل حروف، اعداد و حداقل یک کاراکتر از @#$%& باشد."
