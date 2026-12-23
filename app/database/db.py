from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine,async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL= os.getenv("DATABASE_URL","")

class Base(DeclarativeBase):
    pass

SQL_ECHO = os.getenv("SQL_ECHO", "false").lower() in {"1", "true", "yes"}

engine = create_async_engine(DATABASE_URL, echo=SQL_ECHO, pool_pre_ping=True)
async_session_maker= async_sessionmaker(engine,expire_on_commit=False)

async def get_async_session()->AsyncGenerator[AsyncSession,None]:
    async with async_session_maker() as session:
        yield session

        # Here is the session for this request.
        # After the request is done, come back here and clean it up.

# The schema is managed by Alembic: run `alembic upgrade head`.
