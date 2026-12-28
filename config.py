import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "janakinfra-dev-secret-key-2026")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///janakinfra_office.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), "static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf", "doc", "docx"}

    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "True") == "True"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "noreply@janakinfra.com")

    COMPANY_NAME = os.getenv("COMPANY_NAME", "JANAKINFRA")
    COMPANY_LOGO_URL = os.getenv(
        "COMPANY_LOGO_URL",
        "https://media.licdn.com/dms/image/v2/D4D3DAQFwAGO1gM7DLA/image-scale_191_1128/B4DZ2bF1cRJIAc-/0/1776423492185/janak_infra_cover?e=2147483647&v=beta&t=wv73YHA4234ExIA1BpryTV42dTrLtxx39dMFYOSlupw"
    )
