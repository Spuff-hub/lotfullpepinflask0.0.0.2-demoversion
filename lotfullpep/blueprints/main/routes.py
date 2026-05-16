"""Главная витрина: простая страница «О проекте» (PEP8 на корне вынесен в pep_check)."""
from flask import render_template

from lotfullpep.blueprints.main import bp


@bp.route("/about")
def about():
    return render_template("main/about.html")
