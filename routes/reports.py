from flask import Blueprint, render_template
from flask_login import login_required
from models import User, Attendance, Leave, Payroll, Department, Task
from routes import role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")

@reports_bp.route("/")
@login_required
@role_required("head_admin", "manager")
def index():
    return render_template(
        "reports.html",
        employees_count=User.query.count(),
        attendance_count=Attendance.query.count(),
        leave_count=Leave.query.count(),
        payroll_count=Payroll.query.count(),
        departments=Department.query.all(),
        tasks_completed=Task.query.filter_by(status="Completed").count(),
        tasks_pending=Task.query.filter_by(status="Pending").count(),
    )
