"""Формы проверки PEP8 (капча для анонимов)."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import IntegerField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional, ValidationError


class PepCheckForm(FlaskForm):
    code = TextAreaField("Код Python", validators=[DataRequired(), Length(max=10000)])
    captcha_answer = IntegerField("Ответ (капча)", validators=[Optional()])
    submit = SubmitField("Проверить")

    def validate_code(self, field):
        text = field.data or ""
        if len(text) > 10000:
            raise ValidationError("Превышен лимит 10000 символов.")
