"""Account routes: setup, login and logout, Create account, Forgot password, and a person's own password, name and photo.

  setup and session   the first administrator, login, logout, who am I
  create account      look up the employee ID, send the code, ask for the account
  forgot password     send the code, set a new password
  profile             change password, name and photo
"""
from flask import g, jsonify, request, session

from .helpers import json_body, picture_response, uploaded_bytes


def register_auth_routes(app, accounts, recovery, guards):
    """Connect every account route. Each group of routes is in its own function below."""
    _session_routes(app, accounts, guards)
    _signup_routes(app, recovery)
    _forgot_routes(app, recovery)
    _profile_routes(app, accounts, guards)


def _computer():
    """Which computer is asking. The limits on emailed codes and on ID checks are counted for each computer."""
    return request.headers.get("X-Real-IP") or request.remote_addr or "unknown"


# ---- setup and session -------------------------------------------------------
def _session_routes(app, accounts, guards):
    @app.post("/api/auth/setup")
    def setup():
        data = json_body()
        user = accounts.setup_admin(data.get("first_name"), data.get("last_name"), data.get("username"),
                                    data.get("password"), data.get("confirm"), data.get("email"))
        session["username"] = user["key"]          # the administrator is logged in right away
        return jsonify({"user": user}), 201

    @app.post("/api/auth/login")
    def login():
        data = json_body()
        user = accounts.login(data.get("username"), data.get("password"))
        session.clear()
        session["username"] = user["key"]
        return jsonify({"user": user})

    @app.post("/api/auth/logout")
    @guards.login_required
    def logout():
        accounts.logout(g.user)
        session.clear()
        return jsonify({"status": "logged out"})

    @app.get("/api/auth/me")
    @guards.login_required
    def me():
        return jsonify({"user": g.user})


# ---- Create account (faculty): employee ID and email code, then a password. The administrator approves it. ----
def _signup_routes(app, recovery):
    @app.get("/api/auth/signup/lookup")
    def signup_lookup():
        return jsonify(recovery.lookup(request.args.get("employee_id"), _computer()))

    @app.post("/api/auth/signup/send-code")
    def signup_send_code():
        data = json_body()
        return jsonify(recovery.send_signup_code(data.get("email"), data.get("employee_id"), _computer()))

    @app.post("/api/auth/signup")
    def signup():
        data = json_body()
        user = recovery.sign_up(data.get("email"), data.get("code"), data.get("employee_id"), data.get("first_name"),
                                data.get("last_name"), data.get("password"), data.get("confirm"))
        return jsonify({"user": user, "pending": True}), 201


# ---- Forgot password: email code, then a new password ------------------------
def _forgot_routes(app, recovery):
    @app.post("/api/auth/forgot/send-code")
    def forgot_send_code():
        return jsonify(recovery.send_reset_code(json_body().get("email"), _computer()))

    @app.post("/api/auth/forgot/reset")
    def forgot_reset():
        data = json_body()
        recovery.reset_password(data.get("email"), data.get("code"), data.get("password"), data.get("confirm"))
        return jsonify({"status": "password changed"})


# ---- a person's own password, name and photo ---------------------------------
def _profile_routes(app, accounts, guards):
    @app.post("/api/auth/change-password")
    @guards.login_required
    def change_password():
        data = json_body()
        accounts.change_password(g.user, data.get("current_password"), data.get("new_password"), data.get("confirm"))
        return jsonify({"status": "password changed"})

    @app.post("/api/auth/name")
    @guards.login_required
    def change_name():
        data = json_body()
        return jsonify({"user": accounts.change_name(g.user, data.get("first_name"), data.get("last_name"))})

    @app.post("/api/auth/photo")
    @guards.login_required
    def set_photo():
        return jsonify({"user": accounts.set_photo(g.user, uploaded_bytes())})

    @app.delete("/api/auth/photo")
    @guards.login_required
    def remove_photo():
        return jsonify({"user": accounts.remove_photo(g.user)})

    @app.get("/api/users/<key>/photo")
    @guards.login_required
    def get_photo(key):
        return picture_response(*accounts.photo_file(key))
