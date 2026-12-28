from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError
from models import db, User, Employee, Department, Attendance, Leave, Payroll, Notice, ActivityLog
from routes import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@login_required
@role_required("head_admin", "manager")
def dashboard():
    today = date.today()
    total_employees = User.query.filter_by(role="employee").count()
    total_managers = User.query.filter_by(role="manager").count()
    total_departments = Department.query.count()
    present_today = Attendance.query.filter_by(date=today, status="Present").count()
    absent_today = max(0, total_employees - present_today)
    pending_leaves = Leave.query.filter_by(status="Pending").count()
    total_payroll = db.session.query(db.func.coalesce(db.func.sum(Payroll.net_salary), 0)).scalar()
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(8).all()
    departments = Department.query.all()
    pending_users = User.query.filter_by(is_approved=False).all()

    return render_template(
        "admin_dashboard.html",
        total_employees=total_employees,
        total_managers=total_managers,
        total_departments=total_departments,
        present_today=present_today,
        absent_today=absent_today,
        pending_leaves=pending_leaves,
        total_payroll=total_payroll,
        recent_logs=recent_logs,
        departments=departments,
        pending_users=pending_users,
    )


@admin_bp.route("/employees", methods=["GET", "POST"])
@login_required
@role_required("head_admin", "manager")
def employees():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        emp_id = request.form.get("employee_id", "").strip()
        role = request.form.get("role", "employee").strip()
        if role == "head_admin" and current_user.role != "head_admin":
            role = "employee"

        dept_raw = request.form.get("department_id", "").strip()
        dept_id = int(dept_raw) if dept_raw.isdigit() else None
        designation = request.form.get("designation", "Staff").strip() or "Staff"

        try:
            salary = float(request.form.get("basic_salary") or 0)
        except ValueError:
            salary = 0.0

        password = request.form.get("password", "").strip() or "Welcome@123"

        if not full_name or not username or not email:
            flash("Full name, username, and email are required.", "danger")
            return redirect(url_for("admin.employees"))

        filters = [User.email == email, User.username == username]
        if emp_id:
            filters.append(User.employee_id == emp_id)

        existing_user = User.query.filter(db.or_(*filters)).first()
        if existing_user:
            flash("A user with that email, username, or employee ID already exists.", "danger")
            return redirect(url_for("admin.employees"))

        try:
            user = User(
                employee_id=emp_id or None,
                full_name=full_name,
                username=username,
                email=email,
                phone=phone or None,
                role=role,
                is_approved=True,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            db.session.add(
                Employee(
                    user_id=user.id,
                    department_id=dept_id,
                    designation=designation,
                    basic_salary=salary,
                )
            )
            db.session.add(
                ActivityLog(
                    user_id=current_user.id,
                    action=f"Added {role} {full_name} ({email})",
                )
            )
            db.session.commit()
            flash("Employee added successfully.", "success")
        except IntegrityError:
            db.session.rollback()
            flash("Could not add employee due to duplicate details.", "danger")

        return redirect(url_for("admin.employees"))

    q = request.args.get("q", "").strip()
    query = User.query
    if q:
        query = query.filter(
            (User.full_name.ilike(f"%{q}%"))
            | (User.email.ilike(f"%{q}%"))
            | (User.employee_id.ilike(f"%{q}%"))
        )
    users = query.order_by(User.id.desc()).all()
    departments = Department.query.all()
    return render_template("employees.html", users=users, departments=departments, q=q)


@admin_bp.route("/approve-user/<int:user_id>")
@login_required
@role_required("head_admin")
def approve_user(user_id):
    user = User.query.get_or_404(user_id)
    user.is_approved = True
    db.session.add(ActivityLog(user_id=current_user.id, action=f"Approved account for {user.full_name}"))
    db.session.commit()
    flash(f"Approved {user.full_name}.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/delete-user/<int:user_id>", methods=["POST"])
@login_required
@role_required("head_admin")
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot delete your own Head Admin account.", "warning")
        return redirect(url_for("admin.employees"))

    name = user.full_name
    db.session.delete(user)
    db.session.add(ActivityLog(user_id=current_user.id, action=f"Deleted user {name}"))
    db.session.commit()
    flash(f"Deleted user {name}.", "info")
    return redirect(url_for("admin.employees"))


@admin_bp.route("/notices", methods=["GET", "POST"])
@login_required
def notices():
    if request.method == "POST":
        if not current_user.is_admin_or_manager:
            flash("Only Head Admin or Managers can publish notices.", "danger")
            return redirect(url_for("admin.notices"))

        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        dept_raw = request.form.get("department_id", "").strip()
        dept_id = int(dept_raw) if dept_raw.isdigit() else None
        is_important = bool(request.form.get("is_important"))

        if title and content:
            notice = Notice(
                title=title,
                content=content,
                target_department_id=dept_id,
                is_important=is_important,
                created_by=current_user.id,
            )
            db.session.add(notice)
            db.session.add(ActivityLog(user_id=current_user.id, action=f"Published notice: {title}"))
            db.session.commit()
            flash("Notice published.", "success")
        else:
            flash("Title and content are required.", "warning")
        return redirect(url_for("admin.notices"))

    all_notices = Notice.query.order_by(Notice.created_at.desc()).all()
    departments = Department.query.all()
    return render_template("notices.html", notices=all_notices, departments=departments)
