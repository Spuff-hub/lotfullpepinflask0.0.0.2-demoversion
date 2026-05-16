from flask import Blueprint

bp = Blueprint("forum", __name__, url_prefix="/forum")

from lotfullpep.blueprints.forum import routes  # noqa: E402, F401
