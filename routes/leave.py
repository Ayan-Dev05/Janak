from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Leave, ActivityLog
from routes import role_required

leave_bp = Blueprint("leave", __name__, url_prefix="/leaves")

@leave_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        leave = Leave(
            user_id=current_user.id,
            leave_type=request.form.get("leave_type"),
            start_date=datetime.strptime(request.form.get("start_date"), "%Y-%m-%d").date(),
            end_date=datetime.strptime(request.form.get("end_date"), "%Y-%m-%d").date(),
            reason=request.form.get("reason"),
        )
        db.session.add(leave)
        db.session.commit()
        flash("Leave application submitted.", "success")
        return redirect(url_for("leave.index"))

    leaves = (
        Leave.query.order_by(Leave.created_at.desc()).all()
        if current_user.is_admin_or_manager
        else Leave.query.filter_by(user_id=current_user.id).order_by(Leave.created_at.desc()).all()
    )
    return render_template("leaves.html", leaves=leaves)

@leave_bp.route("/<int:leave_id>/<string:action>", methods=["POST"])
@login_required
@role_required("head_admin", "manager")
def review(leave_id, action):
    leave = Leave.query.get_or_404(leave_id)
    if action in ("Approved", "Rejected"):
        leave.status = action
        leave.reviewed_by = current_user.id
        db.session.add(ActivityLog(user_id=current_user.id, action=f"{action} leave #{leave.id}"))
        db.session.commit()
        flash(f"Leave {action.lower()}.", "info")
    return redirect(url_for("leave.index"))
