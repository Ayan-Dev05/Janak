from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Task, User

tasks_bp = Blueprint("tasks", __name__, url_prefix="/tasks")

@tasks_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST" and current_user.is_admin_or_manager:
        deadline_str = request.form.get("deadline")
        task = Task(
            title=request.form.get("title"),
            description=request.form.get("description"),
            assigned_to=int(request.form.get("assigned_to")),
            assigned_by=current_user.id,
            priority=request.form.get("priority", "Medium"),
            deadline=datetime.strptime(deadline_str, "%Y-%m-%d").date() if deadline_str else None,
        )
        db.session.add(task)
        db.session.commit()
        flash("Task assigned successfully.", "success")
        return redirect(url_for("tasks.index"))

    tasks = (
        Task.query.order_by(Task.created_at.desc()).all()
        if current_user.is_admin_or_manager
        else Task.query.filter_by(assigned_to=current_user.id).order_by(Task.created_at.desc()).all()
    )
    users = User.query.filter_by(is_approved=True).all()
    return render_template("tasks.html", tasks=tasks, users=users)

@tasks_bp.route("/update/<int:task_id>", methods=["POST"])
@login_required
def update(task_id):
    task = Task.query.get_or_404(task_id)
    if current_user.is_admin_or_manager or task.assigned_to == current_user.id:
        task.progress = min(100, max(0, int(request.form.get("progress", task.progress))))
        task.status = request.form.get("status", task.status)
        if task.progress == 100:
            task.status = "Completed"
        db.session.commit()
        flash("Task updated.", "success")
    return redirect(url_for("tasks.index"))
