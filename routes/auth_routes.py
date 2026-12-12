import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from database.db import db
from database.models import User, AuditLog

auth_bp = Blueprint("auth", __name__)
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _safe_next(value):
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return url_for("main.dashboard")


def _audit(action, user):
    db.session.add(AuditLog(action=action, entity_type="User", entity_id=str(user.id)))
    db.session.commit()


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()[:100]
        email = (request.form.get("email") or "").strip().lower()[:254]
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        if len(name) < 2:
            flash("Enter your name (at least 2 characters).", "error")
        elif not EMAIL_RE.fullmatch(email):
            flash("Enter a valid email address.", "error")
        elif len(password) < 10:
            flash("Use a password with at least 10 characters.", "error")
        elif password != confirm:
            flash("The password confirmation does not match.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists. Sign in instead.", "error")
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            try:
                db.session.commit()
                session.clear()
                session["user_id"] = user.id
                session["user_name"] = user.name
                session["user_email"] = user.email
                session.permanent = True
                _audit("account_registered", user)
                flash("Your TRUSTNET AI workspace account is ready.", "success")
                return redirect(url_for("main.dashboard"))
            except IntegrityError:
                db.session.rollback()
                flash("That email is already registered. Sign in instead.", "error")
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))
    next_url = request.form.get("next") or request.args.get("next")
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()[:254]
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()
        if not user or not check_password_hash(user.password_hash, password):
            flash("Email or password is incorrect.", "error")
        else:
            session.clear()
            session["user_id"] = user.id
            session["user_name"] = user.name
            session["user_email"] = user.email
            session.permanent = True
            _audit("user_login", user)
            return redirect(_safe_next(next_url))
    return render_template("login.html", next_url=next_url or "")


@auth_bp.post("/logout")
def logout():
    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id else None
    if user:
        _audit("user_logout", user)
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))
