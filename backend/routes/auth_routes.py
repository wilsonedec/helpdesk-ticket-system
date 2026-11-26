"""Account routes: setup, create account, forgot password, login, logout, who am I, passwords, name and photo."""
from flask import Response, g, jsonify, request, send_file, session

from ..settings import UPLOAD_MAX_BYTES


def register_auth_routes(app, accounts, recovery, guards):
    def computer():
        """Which computer is asking (for the limits on emailed codes)."""
        return request.headers.get("X-Real-IP") or request.remote_addr or "unknown"

    def body():
        return request.get_json(silent=True) or {}

    def uploaded_bytes():
        file = request.files.get("file")
        return file.read(UPLOAD_MAX_BYTES + 1) if file else b""

    @app.post("/api/auth/setup")
    def setup():
        data = body()
        user = accounts.setup_admin(data.get("full_name"), data.get("username"),
                                    data.get("password"), data.get("confirm"), data.get("email"))
        session["username"] = user["key"]          # the administrator is logged in right away
        return jsonify({"user": user}), 201

    # ---- Create account (faculty): email code, then the name and a password ----
    @app.get("/api/auth/signup/people")
    def signup_people():
        return jsonify({"people": recovery.people_to_choose()})

    @app.post("/api/auth/signup/send-code")
    def signup_send_code():
        return jsonify(recovery.send_signup_code(body().get("email"), computer()))

    @app.post("/api/auth/signup")
    def signup():
        data = body()
        user = recovery.sign_up(data.get("email"), data.get("code"), data.get("employee_id"), data.get("password"), data.get("confirm"))
        return jsonify({"user": user}), 201

    # ---- Forgot password: email code, then a new password ----
    @app.post("/api/auth/forgot/send-code")
    def forgot_send_code():
        return jsonify(recovery.send_reset_code(body().get("email"), computer()))

    @app.post("/api/auth/forgot/reset")
    def forgot_reset():
        data = body()
        recovery.reset_password(data.get("email"), data.get("code"), data.get("password"), data.get("confirm"))
        return jsonify({"status": "password changed"})

    @app.post("/api/auth/login")
    def login():
        data = body()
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

    @app.post("/api/auth/change-password")
    @guards.login_required
    def change_password():
        data = body()
        accounts.change_password(g.user, data.get("current_password"), data.get("new_password"), data.get("confirm"))
        return jsonify({"status": "password changed"})

    # ---- profile: name and photo ----------------------------------------
    @app.post("/api/auth/name")
    @guards.login_required
    def change_name():
        return jsonify({"user": accounts.change_name(g.user, body().get("full_name"))})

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
        path, mimetype = accounts.photo_file(key)
        response: Response = send_file(path, mimetype=mimetype)
        response.headers["Cache-Control"] = "private, max-age=86400"      # the ?v= in the address changes with the photo
        return response
