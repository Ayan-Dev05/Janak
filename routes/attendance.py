from datetime import date, datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Attendance, User

attendance_bp = Blueprint("attendance", __name__, url_prefix="/attendance")

@attendance_bp.route("/", methods=["GET"])
@login_required
def index():
    if current_user.is_admin_or_manager:
        records = Attendance.query.order_by(Attendance.date.desc()).limit(100).all()
    else:
        records = Attendance.query.filter_by(user_id=current_user.id).order_by(Attendance.date.desc()).all()
    return render_template("attendance.html", records=records, today=date.today())

@attendance_bp.route("/check-in", methods=["POST"])
@login_required
def check_in():
    today = date.today()
    existing = Attendance.query.filter_by(user_id=current_user.id, date=today).first()
    if existing:
        flash("You have already checked in today.", "warning")
    else:
        now_time = datetime.now().strftime("%H:%M:%S")
        status = "Late" if datetime.now().hour >= 10 else "Present"
        db.session.add(Attendance(user_id=current_user.id, date=today, check_in=now_time, status=status))
        db.session.commit()
        flash(f"Checked in at {now_time} ({status}).", "success")
    return redirect(request.referrer or url_for("attendance.index"))

@attendance_bp.route("/check-out", methods=["POST"])
@login_required
def check_out():
    today = date.today()
    existing = Attendance.query.filter_by(user_id=current_user.id, date=today).first()
    if not existing:
        flash("Please check in first.", "warning")
    elif existing.check_out:
        flash("You have already checked out today.", "info")
    else:
        existing.check_out = datetime.now().strftime("%H:%M:%S")
        db.session.commit()
        flash(f"Checked out at {existing.check_out}.", "success")
    return redirect(request.referrer or url_for("attendance.index"))
