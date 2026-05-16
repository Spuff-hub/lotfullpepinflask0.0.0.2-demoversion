"""Формы админки."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional

from lotfullpep.models.user import UserRole


class CategoryAdminForm(FlaskForm):
    name = StringField("Название", validators=[DataRequired(), Length(max=120)])
    slug = StringField("Slug", validators=[DataRequired(), Length(max=140)])
    description = StringField("Описание", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Сохранить")


class UserRoleForm(FlaskForm):
    role = SelectField(
        "Роль",
        choices=[(r.value, r.value) for r in UserRole],
        validators=[DataRequired()],
    )
    submit = SubmitField("Применить")
