import secrets
from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User, Employee, Department, ActivityLog, PasswordResetToken

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin_or_manager else "employee.dashboard"))
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))
        user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()
        if user and user.check_password(password):
            if not user.is_approved:
                flash("Your account is pending administrator approval.", "warning")
                return redirect(url_for("auth.login"))
            login_user(user, remember=remember)
            db.session.add(ActivityLog(user_id=user.id, action=f"{user.full_name} logged in"))
            db.session.commit()
            return redirect(url_for("admin.dashboard" if user.is_admin_or_manager else "employee.dashboard"))
        flash("Invalid username/email or password.", "danger")
    return render_template("login.html")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    departments = Department.query.all()
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        dept_id = request.form.get("department_id") or None
        designation = request.form.get("designation", "Employee").strip()
        emp_id = request.form.get("employee_id", "").strip() or f"JI-{secrets.randbelow(9000)+1000}"

        # Block public Head Admin registration
        requested_role = request.form.get("role", "employee")
        if requested_role == "head_admin":
            requested_role = "employee"

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("auth.register"))
        if User.query.filter((User.email == email) | (User.username == username)).first():
            flash("Email or username already exists.", "danger")
            return redirect(url_for("auth.register"))

        user = User(
            employee_id=emp_id,
            full_name=full_name,
            username=username,
            email=email,
            phone=phone,
            role=requested_role,
            is_approved=False,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        db.session.add(Employee(user_id=user.id, department_id=dept_id, designation=designation))
        db.session.add(ActivityLog(user_id=user.id, action=f"New registration awaiting approval: {full_name}"))
        db.session.commit()
        flash("Registration submitted! Please wait for admin approval before logging in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html", departments=departments)

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        user = User.query.filter_by(email=email).first()
        if user:
            token = secrets.token_urlsafe(32)
            db.session.add(PasswordResetToken(
                user_id=user.id, token=token, expires_at=datetime.utcnow() + timedelta(hours=1)
            ))
            db.session.commit()
            flash("Password reset link generated (configure SMTP in .env to email it).", "info")
        else:
            flash("If that email exists, a reset link has been sent.", "info")
        return redirect(url_for("auth.login"))
    return render_template("forgot_password.html")

@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out securely.", "info")
    return redirect(url_for("auth.login"))
