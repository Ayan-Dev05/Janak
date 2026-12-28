import io
import base64
import qrcode
from datetime import date
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from models import Attendance, Leave, Task, Payroll, Notice, User

employee_bp = Blueprint("employee", __name__, url_prefix="/employee")

@employee_bp.route("/dashboard")
@login_required
def dashboard():
    today_att = Attendance.query.filter_by(user_id=current_user.id, date=date.today()).first()
    my_leaves = Leave.query.filter_by(user_id=current_user.id).order_by(Leave.created_at.desc()).limit(5).all()
    my_tasks = Task.query.filter_by(assigned_to=current_user.id).all()
    my_payrolls = Payroll.query.filter_by(user_id=current_user.id).order_by(Payroll.generated_at.desc()).limit(3).all()
    notices = Notice.query.order_by(Notice.created_at.desc()).limit(5).all()
    return render_template(
        "employee_dashboard.html",
        today_att=today_att,
        my_leaves=my_leaves,
        my_tasks=my_tasks,
        my_payrolls=my_payrolls,
        notices=notices,
    )

@employee_bp.route("/id-card/<int:user_id>")
@login_required
def id_card(user_id):
    if not current_user.is_admin_or_manager and current_user.id != user_id:
        user_id = current_user.id
    user = User.query.get_or_404(user_id)
    qr = qrcode.make(f"JANAKINFRA | {user.employee_id} | {user.full_name} | {user.email}")
    buf = io.BytesIO()
    qr.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return render_template("id_card.html", user=user, qr_b64=qr_b64)
