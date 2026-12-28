from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Payroll, User
from routes import role_required

payroll_bp = Blueprint("payroll", __name__, url_prefix="/payroll")

@payroll_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST" and current_user.role == "head_admin":
        user_id = int(request.form.get("user_id"))
        month_year = request.form.get("month_year")
        basic = float(request.form.get("basic_salary") or 0)
        hra = float(request.form.get("hra") or 0)
        medical = float(request.form.get("medical_allowance") or 0)
        travel = float(request.form.get("travel_allowance") or 0)
        bonus = float(request.form.get("bonus") or 0)
        overtime = float(request.form.get("overtime") or 0)
        pf = float(request.form.get("pf_deduction") or 0)
        tax = float(request.form.get("professional_tax") or 0)
        other = float(request.form.get("other_deductions") or 0)

        gross = basic + hra + medical + travel + bonus + overtime
        net = gross - (pf + tax + other)

        record = Payroll.query.filter_by(user_id=user_id, month_year=month_year).first()
        if not record:
            record = Payroll(user_id=user_id, month_year=month_year)
            db.session.add(record)

        record.basic_salary = basic
        record.hra = hra
        record.medical_allowance = medical
        record.travel_allowance = travel
        record.bonus = bonus
        record.overtime = overtime
        record.pf_deduction = pf
        record.professional_tax = tax
        record.other_deductions = other
        record.gross_salary = gross
        record.net_salary = net
        record.status = request.form.get("status", "Paid")
        db.session.commit()
        flash("Payroll generated successfully.", "success")
        return redirect(url_for("payroll.index"))

    payrolls = (
        Payroll.query.order_by(Payroll.generated_at.desc()).all()
        if current_user.is_admin_or_manager
        else Payroll.query.filter_by(user_id=current_user.id).order_by(Payroll.generated_at.desc()).all()
    )
    users = User.query.filter_by(is_approved=True).all()
    return render_template("payroll.html", payrolls=payrolls, users=users)
