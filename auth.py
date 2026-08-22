from functools import wraps

from flask import jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.mysql import create_user, ensure_schema, find_user

DEFAULT_USER_PASSWORD = "12345"


def authenticate(user_id: str, password: str) -> bool:
    if password != DEFAULT_USER_PASSWORD:
        return False
    ensure_schema()
    user = find_user(user_id)
    if user is None:
        create_user(user_id, generate_password_hash(password))
        return True
    return check_password_hash(user["password_hash"], password)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please log in before analyzing an image."}), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped
