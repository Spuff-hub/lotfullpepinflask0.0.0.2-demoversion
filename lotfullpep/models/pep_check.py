"""История проверок PEP8: зашифрованный исходный код + открытый JSON результат."""
from __future__ import annotations

from datetime import datetime

from lotfullpep.extensions import db


class CheckHistory(db.Model):
    __tablename__ = "pep_check_history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    # Fernet token (bytes) или base64 в Text — храним LargeBinary
    encrypted_code = db.Column(db.LargeBinary, nullable=False)
    result_json = db.Column(db.Text, nullable=False)  # открытый JSON

    user = db.relationship("User", backref=db.backref("check_history", lazy="dynamic"))

    @property
    def violation_count(self) -> int:
        import json

        try:
            data = json.loads(self.result_json)
            if isinstance(data, list):
                return len(data)
        except (json.JSONDecodeError, TypeError):
            pass
        return 0
