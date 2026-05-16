from flask import Blueprint

bp = Blueprint("pep_check", __name__)

from lotfullpep.blueprints.pep_check import routes  # noqa: E402, F401
