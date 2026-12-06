from __future__ import annotations

from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative class for all ESG Intelligence models."""


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
cors = CORS()
limiter = Limiter(key_func=get_remote_address)
