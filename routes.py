import os
import csv
import io
import secrets
from datetime import datetime, date, timedelta
from decimal import Decimal
from functools import wraps
from flask import (
    render_template, redirect, url_for, flash, request,
    send_file, Response, abort, jsonify
)
from flask_login import login_user, logout_user, login_required, current_user
from flask_mail import Message
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from models import (
    db, User, Employee, Department, Attendance, Leave,
    Payroll, Task, Notice, NoticeAcceptance, PasswordReset,
    ActivityLog, CompanySettings
)

def allowed_file(filename, allowed):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed

def log_activity(action):
    uid = current_user.id if current_user.is_authenticated else None
    db.session.add(ActivityLog(user_id=uid, action=action))
    db.session.commit()

def send_email_safe(mail, app, subject, recipients, body):
    if not app.config.get('MAIL_USERNAME') or not recipients:
        return False
    try:
        msg = Message(subject=subject, recipients=recipients, body=body)
        mail.send(msg)
        return True
    except Exception:
        return False

def management_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_management:
            flash('Access denied. Management privileges required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated

def register_routes(app, mail):

    @app.route('/')
    def index():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        return redirect(url_for('login'))

    # ── Authentication ───────────────────────────────────────────
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        if request.method == 'POST':
            identifier = request.form.get('identifier', '').strip()
            password = request.form.get('password', '')
            remember = bool(request.form.get('remember'))

            user = User.query.filter(
                (User.username == identifier) | (User.email == identifier)
            ).first()

            if user and user.check_password(password):
                if not user.is_active:
                    flash('Account is deactivated. Contact HR.', 'danger')
                    return redirect(url_for('login'))
                if not user.is_approved:
                    flash('Your management account is pending Head Manager approval.', 'warning')
                    return redirect(url_for('login'))
                login_user(user, remember=remember)
                log_activity(f'User {user.username} logged in.')
                return redirect(url_for('dashboard'))
            flash('Invalid username/email or password.', 'danger')
        return render_template('login.html')

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        departments = Department.query.all()
        if request.method == 'POST':
            full_name = request.form.get('full_name', '').strip()
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip().lower()
            phone = request.form.get('phone', '').strip()
            emp_code = request.form.get('employee_code', '').strip() or f"JI-{secrets.randbelow(9000)+1000}"
            password = request.form.get('password', '')
            confirm = request.form.get('confirm_password', '')
            role = request.form.get('role', 'employee')
            dept_id = request.form.get('department_id') or None
            designation = request.form.get('designation', '').strip()
            gender = request.form.get('gender', 'Other')
            dob_str = request.form.get('dob')
            address = request.form.get('address', '').strip()

            if password != confirm or len(password) < 6:
                flash('Passwords must match and be at least 6 characters.', 'danger')
                return render_template('register.html', departments=departments)
            if User.query.filter((User.username == username) | (User.email == email)).first():
                flash('Username or email already registered.', 'danger')
                return render_template('register.html', departments=departments)

            # Security rule: non-employee self-registrations require approval
            is_approved = (role == 'employee')
            if role not in ('employee', 'manager', 'head_manager'):
                role = 'employee'

            user = User(username=username, email=email, role=role, is_approved=is_approved)
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            photo_name = 'default.png'
            file = request.files.get('profile_photo')
            if file and file.filename and allowed_file(file.filename, app.config['ALLOWED_EXTENSIONS']):
                photo_name = f"u{user.id}_{secure_filename(file.filename)}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], photo_name))

            emp = Employee(
                user_id=user.id, employee_code=emp_code, full_name=full_name,
                phone=phone, gender=gender,
                dob=datetime.strptime(dob_str, '%Y-%m-%d').date() if dob_str else None,
                address=address, department_id=int(dept_id) if dept_id else None,
                designation=designation, profile_photo=photo_name
            )
            db.session.add(emp)
            db.session.commit()

            send_email_safe(mail, app, 'Welcome to JANAKINFRA', [email],
                            f'Hello {full_name}, your JANAKINFRA account ({username}) has been created.')
            msg = 'Registration successful! You can now log in.' if is_approved else \
                  'Account created! Management roles require approval before login.'
            flash(msg, 'success')
            return redirect(url_for('login'))

        return render_template('register.html', departments=departments)

    @app.route('/logout')
    @login_required
    def logout():
        log_activity(f'User {current_user.username} logged out.')
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('login'))

    @app.route('/forgot-password', methods=['GET', 'POST'])
    def forgot_password():
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            user = User.query.filter_by(email=email).first()
            if user:
                token = secrets.token_urlsafe(32)
                db.session.add(PasswordReset(
                    user_id=user.id, token=token,
                    expires_at=datetime.utcnow() + timedelta(hours=1)
                ))
                db.session.commit()
                reset_link = url_for('forgot_password', token=token, _external=True)
                send_email_safe(mail, app, 'JANAKINFRA Password Reset', [email],
                                f'Reset your password using this link (valid 1 hour):\n{reset_link}')
            flash('If the email exists, a password reset link has been sent.', 'info')
            return redirect(url_for('login'))
        return render_template('forgot_password.html')

    # ── Dashboards ───────────────────────────────────────────────
    @app.route('/dashboard')
    @login_required
    def dashboard():
        today = date.today()
        if current_user.is_management:
            stats = {
                     'total_employees': Employee.query.count(),
                     'total_managers': User.query.filter(User.role.in_(['head_manager', 'manager'])).count(),
                     'present_today': Attendance.query.filter_by(date=today, status='Present').count(),
                     'absent_today': Attendance.query.filter_by(date=today, status='Absent').count(),
                     'pending_leaves': Leave.query.filter_by(status='Pending').count(),
                     'total_departments': Department.query.count(),
        }

            recent_activities = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(8).all()
            notices = Notice.query.order_by(Notice.created_at.desc()).limit(5).all()
            pending_approvals = User.query.filter_by(is_approved=False).all()
            payroll_total = db.session.query(db.func.coalesce(db.func.sum(Payroll.net_salary), 0)).filter_by(
                month=today.month, year=today.year
            ).scalar()
            template = 'head_manager_dashboard.html' if current_user.role == 'head_manager' else 'manager_dashboard.html'
            return render_template(
                template, stats=stats, recent_activities=recent_activities,
                notices=notices, pending_approvals=pending_approvals, payroll_total=payroll_total
            )
        else:
            emp = current_user.employee
            my_tasks = Task.query.filter_by(assigned_to=emp.id).order_by(Task.deadline.asc()).all()
            my_leaves = Leave.query.filter_by(employee_id=emp.id).order_by(Leave.created_at.desc()).limit(5).all()
            my_att = Attendance.query.filter_by(employee_id=emp.id, date=today).first()
            notices = Notice.query.order_by(Notice.created_at.desc()).limit(5).all()
            return render_template(
                'employee_dashboard.html', emp=emp, my_tasks=my_tasks,
                my_leaves=my_leaves, my_att=my_att, notices=notices
            )

    @app.route('/approve-user/<int:user_id>', methods=['POST'])
    @login_required
    @management_required
    def approve_user(user_id):
        u = db.session.get(User, user_id)
        if u:
            u.is_approved = True
            db.session.commit()
            log_activity(f'Approved account: {u.username}')
            flash(f'Account {u.username} approved.', 'success')
        return redirect(url_for('dashboard'))

    # ── Employees ────────────────────────────────────────────────
    @app.route('/employees', methods=['GET', 'POST'])
    @login_required
    @management_required
    def employees():
        if request.method == 'POST':
            full_name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip().lower()
            username = request.form.get('username', '').strip()
            password = request.form.get('password', 'Welcome@123')
            role = request.form.get('role', 'employee')
            dept_id = request.form.get('department_id') or None
            designation = request.form.get('designation', '').strip()
            salary = Decimal(request.form.get('basic_salary') or '0')
            code = request.form.get('employee_code', '').strip() or f"JI-{secrets.randbelow(9000)+1000}"

            if User.query.filter((User.username == username) | (User.email == email)).first():
                flash('Username or email already exists.', 'danger')
            else:
                u = User(username=username, email=email, role=role, is_approved=True)
                u.set_password(password)
                db.session.add(u)
                db.session.flush()
                emp = Employee(
                    user_id=u.id, employee_code=code, full_name=full_name,
                    phone=request.form.get('phone', ''),
                    department_id=int(dept_id) if dept_id else None,
                    designation=designation, basic_salary=salary
                )
                db.session.add(emp)
                db.session.commit()
                log_activity(f'Added employee {full_name} ({code})')
                flash('Employee added successfully.', 'success')
            return redirect(url_for('employees'))

        q = request.args.get('q', '').strip()
        query = Employee.query
        if q:
            query = query.filter(
                Employee.full_name.ilike(f'%{q}%') | Employee.employee_code.ilike(f'%{q}%')
            )
        return render_template('employees.html', employees=query.all(), departments=Department.query.all(), q=q)

    @app.route('/employees/delete/<int:emp_id>', methods=['POST'])
    @login_required
    @management_required
    def delete_employee(emp_id):
        emp = db.session.get(Employee, emp_id)
        if emp and emp.user_id != current_user.id:
            db.session.delete(emp.user)
            db.session.commit()
            log_activity(f'Deleted employee {emp.full_name}')
            flash('Employee deleted.', 'success')
        return redirect(url_for('employees'))

    # ── Attendance ───────────────────────────────────────────────
    @app.route('/attendance', methods=['GET', 'POST'])
    @login_required
    def attendance():
        today = date.today()
        if request.method == 'POST':
            action = request.form.get('action')
            emp = current_user.employee
            if action in ('checkin', 'checkout'):
                rec = Attendance.query.filter_by(employee_id=emp.id, date=today).first()
                now_time = datetime.now().time()
                if action == 'checkin':
                    if not rec:
                        status = 'Late' if now_time.hour >= 10 else 'Present'
                        rec = Attendance(employee_id=emp.id, date=today, check_in=now_time, status=status)
                        db.session.add(rec)
                        db.session.commit()
                        flash(f'Checked in at {now_time.strftime("%H:%M")} ({status}).', 'success')
                else:
                    if rec and not rec.check_out:
                        rec.check_out = now_time
                        db.session.commit()
                        flash(f'Checked out at {now_time.strftime("%H:%M")}.', 'success')
            elif action == 'mark' and current_user.is_management:
                emp_id = int(request.form.get('employee_id'))
                att_date = datetime.strptime(request.form.get('date'), '%Y-%m-%d').date()
                status = request.form.get('status')
                rec = Attendance.query.filter_by(employee_id=emp_id, date=att_date).first()
                if rec:
                    rec.status = status
                else:
                    db.session.add(Attendance(employee_id=emp_id, date=att_date, status=status))
                db.session.commit()
                flash('Attendance updated.', 'success')
            return redirect(url_for('attendance'))

        if current_user.is_management:
            records = Attendance.query.order_by(Attendance.date.desc()).limit(100).all()
            emps = Employee.query.all()
        else:
            records = Attendance.query.filter_by(employee_id=current_user.employee.id).order_by(Attendance.date.desc()).all()
            emps = []
        return render_template('attendance.html', records=records, employees=emps, today=today)

    # ── Leaves ───────────────────────────────────────────────────
    @app.route('/leave', methods=['GET', 'POST'])
    @login_required
    def leave():
        if request.method == 'POST':
            emp = current_user.employee
            start = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
            end = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
            days = max((end - start).days + 1, 1)
            lv = Leave(
                employee_id=emp.id,
                leave_type=request.form.get('leave_type'),
                start_date=start, end_date=end, days=days,
                reason=request.form.get('reason', '').strip()
            )
            db.session.add(lv)
            db.session.commit()
            log_activity(f'{emp.full_name} applied for {days} day(s) {lv.leave_type} leave.')
            flash('Leave application submitted.', 'success')
            return redirect(url_for('leave'))

        leaves = Leave.query.order_by(Leave.created_at.desc()).all() if current_user.is_management \
            else Leave.query.filter_by(employee_id=current_user.employee.id).order_by(Leave.created_at.desc()).all()
        return render_template('leave.html', leaves=leaves)

    @app.route('/leave/action/<int:leave_id>/<string:status>', methods=['POST'])
    @login_required
    @management_required
    def leave_action(leave_id, status):
        lv = db.session.get(Leave, leave_id)
        if lv and status in ('Approved', 'Rejected'):
            lv.status = status
            lv.reviewed_by = current_user.id
            if status == 'Approved' and lv.employee.leave_balance >= lv.days:
                lv.employee.leave_balance -= lv.days
            db.session.commit()
            send_email_safe(mail, app, f'Leave {status}', [lv.employee.user.email],
                            f'Your {lv.leave_type} leave ({lv.start_date} to {lv.end_date}) has been {status}.')
            flash(f'Leave {status.lower()}.', 'success')
        return redirect(url_for('leave'))

    # ── Payroll ──────────────────────────────────────────────────
    @app.route('/payroll', methods=['GET', 'POST'])
    @login_required
    def payroll():
        if request.method == 'POST' and current_user.is_management:
            emp_id = int(request.form.get('employee_id'))
            month = int(request.form.get('month'))
            year = int(request.form.get('year'))
            basic = Decimal(request.form.get('basic_salary') or '0')
            allowances = Decimal(request.form.get('allowances') or '0')
            bonuses = Decimal(request.form.get('bonuses') or '0')
            deductions = Decimal(request.form.get('deductions') or '0')
            net = basic + allowances + bonuses - deductions
            status = request.form.get('payment_status', 'Pending')

            rec = Payroll.query.filter_by(employee_id=emp_id, month=month, year=year).first()
            if rec:
                rec.basic_salary, rec.allowances, rec.bonuses, rec.deductions = basic, allowances, bonuses, deductions
                rec.net_salary, rec.payment_status = net, status
            else:
                rec = Payroll(
                    employee_id=emp_id, month=month, year=year,
                    basic_salary=basic, allowances=allowances, bonuses=bonuses,
                    deductions=deductions, net_salary=net, payment_status=status,
                    paid_date=date.today() if status == 'Paid' else None
                )
                db.session.add(rec)
            db.session.commit()
            flash('Payroll record saved.', 'success')
            return redirect(url_for('payroll'))

        records = Payroll.query.order_by(Payroll.year.desc(), Payroll.month.desc()).all() \
            if current_user.is_management else Payroll.query.filter_by(employee_id=current_user.employee.id).all()
        return render_template('payroll.html', records=records, employees=Employee.query.all())

    @app.route('/payroll/slip/<int:payroll_id>')
    @login_required
    def salary_slip_pdf(payroll_id):
        rec = db.session.get(Payroll, payroll_id)
        if not rec or (not current_user.is_management and rec.employee_id != current_user.employee.id):
            abort(403)
        buf = io.BytesIO()
        p = canvas.Canvas(buf, pagesize=A4)
        p.setFont('Helvetica-Bold', 18)
        p.drawString(50, 790, 'JANAKINFRA - SALARY SLIP')
        p.setFont('Helvetica', 12)
        p.drawString(50, 755, f'Employee: {rec.employee.full_name} ({rec.employee.employee_code})')
        p.drawString(50, 735, f'Period: {rec.month}/{rec.year}')
        p.drawString(50, 715, f'Status: {rec.payment_status}')
        p.line(50, 700, 540, 700)
        p.drawString(50, 675, f'Basic Salary:  Rs. {rec.basic_salary:.2f}')
        p.drawString(50, 655, f'Allowances:    Rs. {rec.allowances:.2f}')
        p.drawString(50, 635, f'Bonuses:       Rs. {rec.bonuses:.2f}')
        p.drawString(50, 615, f'Deductions:   -Rs. {rec.deductions:.2f}')
        p.setFont('Helvetica-Bold', 13)
        p.drawString(50, 580, f'Net Salary:    Rs. {rec.net_salary:.2f}')
        p.showPage()
        p.save()
        buf.seek(0)
        return send_file(buf, as_attachment=True, download_name=f'slip_{rec.employee.employee_code}_{rec.month}_{rec.year}.pdf')

    # ── Tasks ────────────────────────────────────────────────────
    @app.route('/tasks', methods=['GET', 'POST'])
    @login_required
    def tasks():
        if request.method == 'POST' and current_user.is_management:
            deadline = request.form.get('deadline')
            t = Task(
                title=request.form.get('title', '').strip(),
                description=request.form.get('description', '').strip(),
                assigned_to=int(request.form.get('assigned_to')),
                assigned_by=current_user.id,
                priority=request.form.get('priority', 'Medium'),
                deadline=datetime.strptime(deadline, '%Y-%m-%d').date() if deadline else None
            )
            db.session.add(t)
            db.session.commit()
            flash('Task assigned successfully.', 'success')
            return redirect(url_for('tasks'))

        all_tasks = Task.query.order_by(Task.created_at.desc()).all() if current_user.is_management \
            else Task.query.filter_by(assigned_to=current_user.employee.id).order_by(Task.created_at.desc()).all()
        return render_template('tasks.html', tasks=all_tasks, employees=Employee.query.all())

    @app.route('/tasks/status/<int:task_id>', methods=['POST'])
    @login_required
    def update_task_status(task_id):
        t = db.session.get(Task, task_id)
        if t and (current_user.is_management or t.assigned_to == current_user.employee.id):
            t.status = request.form.get('status', t.status)
            db.session.commit()
            flash('Task status updated.', 'success')
        return redirect(url_for('tasks'))

    # ── Departments ──────────────────────────────────────────────
    @app.route('/departments', methods=['GET', 'POST'])
    @login_required
    @management_required
    def departments():
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            desc = request.form.get('description', '').strip()
            mgr_id = request.form.get('manager_id') or None
            if name and not Department.query.filter_by(name=name).first():
                db.session.add(Department(name=name, description=desc, manager_id=int(mgr_id) if mgr_id else None))
                db.session.commit()
                flash('Department created.', 'success')
            return redirect(url_for('departments'))
        return render_template('departments.html', departments=Department.query.all(), employees=Employee.query.all())

    # ── Notices ──────────────────────────────────────────────────
    @app.route('/notices', methods=['GET', 'POST'])
    @login_required
    def notices():
        if request.method == 'POST' and current_user.is_management:
            n = Notice(
                title=request.form.get('title', '').strip(),
                content=request.form.get('content', '').strip(),
                created_by=current_user.id,
                is_important=bool(request.form.get('is_important'))
            )
            db.session.add(n)
            db.session.commit()
            flash('Notice published.', 'success')
            return redirect(url_for('notices'))
        accepted_ids = {na.notice_id for na in NoticeAcceptance.query.filter_by(employee_id=current_user.employee.id).all()}
        return render_template('notices.html', notices=Notice.query.order_by(Notice.created_at.desc()).all(), accepted_ids=accepted_ids)

    @app.route('/notices/accept/<int:notice_id>', methods=['POST'])
    @login_required
    def accept_notice(notice_id):
        emp_id = current_user.employee.id
        if not NoticeAcceptance.query.filter_by(notice_id=notice_id, employee_id=emp_id).first():
            db.session.add(NoticeAcceptance(notice_id=notice_id, employee_id=emp_id))
            db.session.commit()
            flash('Notice acknowledged.', 'success')
        return redirect(url_for('notices'))

    # ── Reports ──────────────────────────────────────────────────
    @app.route('/reports')
    @login_required
    @management_required
    def reports():
        return render_template('reports.html')

    @app.route('/reports/export/<string:report_type>')
    @login_required
    @management_required
    def export_csv(report_type):
        output = io.StringIO()
        writer = csv.writer(output)
        if report_type == 'employees':
            writer.writerow(['Code', 'Name', 'Designation', 'Status', 'Basic Salary'])
            for e in Employee.query.all():
                writer.writerow([e.employee_code, e.full_name, e.designation, e.status, e.basic_salary])
        elif report_type == 'attendance':
            writer.writerow(['Date', 'Employee', 'Check In', 'Check Out', 'Status'])
            for a in Attendance.query.order_by(Attendance.date.desc()).all():
                writer.writerow([a.date, a.employee.full_name, a.check_in, a.check_out, a.status])
        elif report_type == 'payroll':
            writer.writerow(['Employee', 'Month', 'Year', 'Basic', 'Allowances', 'Bonuses', 'Deductions', 'Net', 'Status'])
            for p in Payroll.query.all():
                writer.writerow([p.employee.full_name, p.month, p.year, p.basic_salary, p.allowances, p.bonuses, p.deductions, p.net_salary, p.payment_status])
        output.seek(0)
        return Response(
            output.getvalue(), mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=janakinfra_{report_type}.csv'}
        )

    # ── Profile & Settings ───────────────────────────────────────
    @app.route('/profile', methods=['GET', 'POST'])
    @login_required
    def profile():
        emp = current_user.employee
        if request.method == 'POST':
            emp.full_name = request.form.get('full_name', emp.full_name)
            emp.phone = request.form.get('phone', emp.phone)
            emp.address = request.form.get('address', emp.address)
            file = request.files.get('profile_photo')
            if file and file.filename and allowed_file(file.filename, app.config['ALLOWED_EXTENSIONS']):
                fname = f"u{current_user.id}_{secure_filename(file.filename)}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
                emp.profile_photo = fname
            db.session.commit()
            flash('Profile updated.', 'success')
            return redirect(url_for('profile'))
        return render_template('profile.html', emp=emp)

    @app.route('/settings', methods=['GET', 'POST'])
    @login_required
    @management_required
    def settings():
        cs = CompanySettings.query.first()
        if request.method == 'POST':
            cs.company_name = request.form.get('company_name', cs.company_name)
            cs.company_email = request.form.get('company_email', cs.company_email)
            cs.company_phone = request.form.get('company_phone', cs.company_phone)
            cs.address = request.form.get('address', cs.address)
            db.session.commit()
            flash('Company settings updated.', 'success')
            return redirect(url_for('settings'))
        return render_template('settings.html', settings=cs)
