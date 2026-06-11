import os
from dotenv import load_dotenv

load_dotenv()

DB_URI =os.getenv("DB_URI")

MAIL_USERNAME="964687160@qq.com"  # 964687160@qq.com
MAIL_PASSWORD=os.getenv("MAIL_PASSWORD")
MAIL_FROM="964687160@qq.com"    # 964687160@qq.com
MAIL_PORT=587
MAIL_SERVER="smtp.qq.com"
MAIL_FROM_NAME="preainameapp"
MAIL_STARTTLS=True
MAIL_SSL_TLS=False

from datetime import timedelta
JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY")

JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15)
JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=30)
