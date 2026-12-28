import os
from flask import Flask, redirect, url_for
from flask_login import LoginManager, current_user
from flask_mail import Mail
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db, User, Department, Employee, ActivityLog

mail = Mail()
csrf = CSRFProtect()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Use /tmp on serverless environments (like Vercel) if default upload path isn't writable
    upload_folder = app.config["UPLOAD_FOLDER"]
    try:
        os.makedirs(upload_folder, exist_ok=True)
    except OSError:
        upload_folder = "/tmp/uploads"
        app.config["UPLOAD_FOLDER"] = upload_folder
        os.makedirs(upload_folder, exist_ok=True)

    db.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.context_processor
    def inject_globals():
        return {
            "COMPANY_NAME": app.config["COMPANY_NAME"],
            "COMPANY_LOGO_URL": app.config["COMPANY_LOGO_URL"],
        }

    # Register blueprints
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.manager import manager_bp
    from routes.employee import employee_bp
    from routes.attendance import attendance_bp
    from routes.leave import leave_bp
    from routes.tasks import tasks_bp
    from routes.payroll import payroll_bp
    from routes.reports import reports_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(manager_bp)
    app.register_blueprint(employee_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(leave_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(payroll_bp)
    app.register_blueprint(reports_bp)

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            if current_user.is_admin_or_manager:
                return redirect(url_for("admin.dashboard"))
            return redirect(url_for("employee.dashboard"))
        return redirect(url_for("auth.login"))

    with app.app_context():
        try:
            db.create_all()
            seed_defaults()
        except Exception as exc:
            app.logger.warning(f"Database init skipped/failed at startup: {exc}")

    return app


def seed_defaults():
    if not Department.query.first():
        for name in [
            "Engineering",
            "Civil & Infrastructure",
            "Human Resources",
            "Finance & Accounts",
            "Operations",
        ]:
            db.session.add(Department(name=name, description=f"{name} Department"))
        db.session.commit()

    if not User.query.filter_by(username="admin").first():
        dept = Department.query.first()
        admin = User(
            employee_id="JI-0001",
            full_name="System Head Admin",
            username="admin",
            email="admin@janakinfra.com",
            phone="+91-9800000001",
            role="head_admin",
            is_approved=True,
            is_verified=True,
        )
        admin.set_password("Admin@123")
        db.session.add(admin)
        db.session.flush()
        db.session.add(
            Employee(
                user_id=admin.id,
                department_id=dept.id if dept else None,
                designation="Managing Director",
                basic_salary=120000.0,
            )
        )
        db.session.add(
            ActivityLog(
                user_id=admin.id,
                action="Initialized JANAKINFRA system & default Head Admin",
            )
        )
        db.session.commit()


# Top-level Flask application instance required by Vercel & WSGI servers
app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
