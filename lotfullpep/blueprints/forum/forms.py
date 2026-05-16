"""Формы форума."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class ThreadForm(FlaskForm):
    title = StringField("Заголовок", validators=[DataRequired(), Length(max=255)])
    body = TextAreaField("Текст (Markdown)", validators=[DataRequired(), Length(max=20000)])
    submit = SubmitField("Создать тему")


class PostForm(FlaskForm):
    body = TextAreaField("Сообщение", validators=[DataRequired(), Length(max=20000)])
    submit = SubmitField("Отправить")


class SearchForm(FlaskForm):
    class Meta:
        csrf = False

    q = StringField("Поиск", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Искать")
