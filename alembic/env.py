import os

from sqlalchemy import create_engine

from alembic import context
from app.models import Base

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///sentinel.db"))
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
