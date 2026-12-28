from flask import Blueprint, redirect, url_for
from flask_login import login_required
from routes import role_required

manager_bp = Blueprint("manager", __name__, url_prefix="/manager")

@manager_bp.route("/dashboard")
@login_required
@role_required("manager", "head_admin")
def dashboard():
    return redirect(url_for("admin.dashboard"))
