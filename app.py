import os
from flask import Flask
from flask_login import LoginManager
from flask_mail import Mail
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db, User, Employee, Department, CompanySettings

mail = Mail()
csrf = CSRFProtect()
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    from routes import register_routes
    register_routes(app, mail)

    with app.app_context():
        db.create_all()
        seed_initial_data()

    return app

def seed_initial_data():
    if not CompanySettings.query.first():
        db.session.add(CompanySettings(company_name='JANAKINFRA', company_email='hr@janakinfra.com'))
        db.session.commit()

    if not Department.query.first():
        for name, desc in [
            ('Engineering', 'Infrastructure & Software Engineering'),
            ('Human Resources', 'People Operations & Hiring'),
            ('Finance', 'Accounts, Billing & Payroll'),
            ('Operations', 'Site & Project Operations')
        ]:
            db.session.add(Department(name=name, description=desc))
        db.session.commit()

    if not User.query.filter_by(username='admin').first():
        dept = Department.query.first()
        u = User(username='admin', email='admin@janakinfra.com', role='head_manager', is_approved=True)
        u.set_password('Admin@123')
        db.session.add(u)
        db.session.flush()
        emp = Employee(
            user_id=u.id, employee_code='JI-001', full_name='Head Manager',
            designation='Chief Operations Head', department_id=dept.id if dept else None,
            basic_salary=120000.00
        )
        db.session.add(emp)
        db.session.commit()

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
