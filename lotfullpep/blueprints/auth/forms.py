"""Формы аутентификации и профиля."""
from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError

from lotfullpep.extensions import db
from lotfullpep.models import User


class RegistrationForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=255)])
    name = StringField("Имя", validators=[DataRequired(), Length(min=2, max=120)])
    password = PasswordField("Пароль", validators=[DataRequired(), Length(min=10, max=128)])
    password2 = PasswordField(
        "Повтор пароля",
        validators=[DataRequired(), EqualTo("password", message="Пароли должны совпадать.")],
    )
    submit = SubmitField("Зарегистрироваться")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError("Этот email уже зарегистрирован.")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Пароль", validators=[DataRequired()])
    remember = BooleanField("Запомнить меня")
    submit = SubmitField("Войти")


class ChangePasswordForm(FlaskForm):
    old_password = PasswordField("Текущий пароль", validators=[DataRequired()])
    password = PasswordField("Новый пароль", validators=[DataRequired(), Length(min=10, max=128)])
    password2 = PasswordField(
        "Повтор нового пароля",
        validators=[DataRequired(), EqualTo("password", message="Пароли должны совпадать.")],
    )
    submit = SubmitField("Сменить пароль")


class ProfileForm(FlaskForm):
    name = StringField("Имя", validators=[DataRequired(), Length(min=2, max=120)])
    privacy_show_checks = BooleanField("Показывать историю проверок PEP8 в публичном профиле")
    avatar_is_public = BooleanField("Публичный аватар (иначе — только владельцу/админу)")
    avatar = FileField(
        "Аватар (PNG/JPEG, до 2 МБ)",
        validators=[
            Optional(),
            FileAllowed(["png", "jpg", "jpeg"], "Только PNG или JPEG."),
        ],
    )
    submit = SubmitField("Сохранить")
