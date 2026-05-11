import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    """Central application configuration.

    Values are read from `.env` so another developer can run this project
    without changing source code. DATABASE_URL points to the MySQL database.
    """
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:password@localhost:3306/jeevan_raksha_pharmacy",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }
    JSON_SORT_KEYS = False
