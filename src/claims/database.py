"""Database connection setup.

SQLite = the whole database is one file (claims.db). Switching to PostgreSQL
later means changing only DATABASE_URL.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = "sqlite:///claims.db"

engine = create_engine(DATABASE_URL)

# A "session" is one unit of work with the database: you load/change objects,
# then commit() to save everything at once (or nothing, if an error occurs).
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every class that inherits from Base becomes a database table."""
