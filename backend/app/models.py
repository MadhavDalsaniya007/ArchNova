from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, JSON, String
from app.db import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(190), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    credits = Column(Integer, nullable=False, default=20)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Guest(Base):
    __tablename__ = "guests"

    id = Column(String(64), primary_key=True)
    credits = Column(Integer, nullable=False, default=20)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Plan(Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    guest_id = Column(String(64), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    requirements_json = Column(JSON, nullable=False)
    plan_json = Column(JSON, nullable=False)
    score = Column(Float, nullable=False, default=0.0)
    vastu_score = Column(Float, nullable=False, default=0.0)
    cost = Column(Float, nullable=False, default=0.0)
    share_id = Column(String(32), unique=True, nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class CreditsLog(Base):
    __tablename__ = "credits_log"

    id = Column(Integer, primary_key=True, index=True)
    owner = Column(String(80), nullable=False, index=True)
    delta = Column(Integer, nullable=False)
    reason = Column(String(160), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Activity(Base):
    __tablename__ = "activity"

    id = Column(Integer, primary_key=True, index=True)
    owner = Column(String(80), nullable=False, index=True)
    action = Column(String(160), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
