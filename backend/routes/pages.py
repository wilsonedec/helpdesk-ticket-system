"""The HTML pages: /setup, /login, /register, /forgot and the app itself (/)."""
from flask import redirect, render_template, url_for


def register_page_routes(app, accounts, guards):
    """Connect the HTML pages: the app itself, login, Create account, Forgot password and Setup."""
    @app.get("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="img/favicon.ico"))

    @app.get("/")
    def home():
        if not accounts.has_users():
            return redirect("/setup")
        if guards.current_user() is None:
            return redirect("/login")
        return render_template("app.html")

    @app.get("/login")
    def login_page():
        if not accounts.has_users():
            return redirect("/setup")
        if guards.current_user() is not None:
            return redirect("/")
        return render_template("login.html")

    @app.get("/register")
    def register_page():
        if not accounts.has_users():
            return redirect("/setup")
        if guards.current_user() is not None:
            return redirect("/")
        return render_template("create-account.html")

    @app.get("/forgot")
    def forgot_page():
        if not accounts.has_users():
            return redirect("/setup")
        if guards.current_user() is not None:
            return redirect("/")
        return render_template("forgot-password.html")

    @app.get("/setup")
    def setup_page():
        if accounts.has_users():
            return redirect("/login")
        return render_template("first-time-setup.html")
