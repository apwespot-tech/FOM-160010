from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint, func


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    event_date: Mapped[datetime] = mapped_column(DateTime)
    invite_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(10), default="vote", server_default="vote")
    movie_limit: Mapped[int] = mapped_column(default=3, server_default="3")
    spin_seconds: Mapped[int] = mapped_column(default=10, server_default="10")
    countdown_seconds: Mapped[int] = mapped_column(default=0, server_default="0")
    wheel_mode: Mapped[str] = mapped_column(
        String(20), default="classic", server_default="classic"
    )
    start_mode: Mapped[str] = mapped_column(
        String(12), default="manual", server_default="manual"
    )
    idle_minutes: Mapped[int] = mapped_column(default=10, server_default="10")
    spin_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class EventParticipant(Base):
    __tablename__ = "event_participants"

    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Movie(Base):
    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    genre: Mapped[str] = mapped_column(String(50))
    poster_url: Mapped[str | None] = mapped_column(String(500), default=None)
    added_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Vote(Base):
    __tablename__ = "votes"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_vote_event_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

class WheelSpin(Base):
    __tablename__ = "wheel_spins"
    __table_args__ = (
        UniqueConstraint("event_id", "round_no", name="uq_spin_event_round"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    round_no: Mapped[int]
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id", ondelete="CASCADE"))
    sectors: Mapped[list[int]] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    duration_ms: Mapped[int]
    turns: Mapped[int]
    sector_offset: Mapped[float]