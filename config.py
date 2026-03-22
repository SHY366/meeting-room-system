import os
from datetime import timedelta
from dotenv import load_dotenv
load_dotenv()

# 所有敏感信息都从.env文件读取
SECRET_KEY = os.getenv("SECRET_KEY")
PERMANENT_SESSION_LIFETIME = timedelta(days=7)

# 数据库配置
MYSQL_HOST = os.getenv("MYSQL_HOST")
MYSQL_PORT = int(os.getenv("MYSQL_PORT"))
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_DB = os.getenv("MYSQL_DB")
SQLALCHEMY_DATABASE_URI = f'mysql+mysqldb://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8'

# 邮箱配置
MAIL_SERVER = os.getenv("MAIL_SERVER")
MAIL_USE_SSL = True
MAIL_PORT = int(os.getenv("MAIL_PORT"))
MAIL_USERNAME = os.getenv("MAIL_USERNAME")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER")