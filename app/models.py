import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import relationship

from app.database import Base


def new_id():
    return str(uuid.uuid4())


def utc_now():
    return datetime.now(timezone.utc)


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String, primary_key=True, default=new_id)
    family_name = Column(String, nullable=False)
    given_name = Column(String, nullable=False)
    gender = Column(String, nullable=False)
    birth_date = Column(Date, nullable=False)
    deceased_at = Column(DateTime)
    created_by = Column(String, nullable=False)
    created_by_role = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    conditions = relationship("Condition", order_by="Condition.started_at")


class Encounter(Base):
    __tablename__ = "encounters"

    id = Column(String, primary_key=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    code = Column(String, nullable=False)
    code_system = Column(String, nullable=False)
    label = Column(String, nullable=False)
    started_at = Column(DateTime, nullable=False)
    ended_at = Column(DateTime)


class Observation(Base):
    __tablename__ = "observations"

    id = Column(String, primary_key=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    encounter_id = Column(String, ForeignKey("encounters.id"))
    code = Column(String, nullable=False)
    code_system = Column(String, nullable=False)
    label = Column(String, nullable=False)
    observed_at = Column(DateTime, nullable=False)
    value_number = Column(Float)
    unit = Column(String)
    value_text = Column(String)
    components = relationship("ObservationComponent", lazy="selectin")


class ObservationComponent(Base):
    __tablename__ = "observation_components"

    observation_id = Column(String, ForeignKey("observations.id"), primary_key=True)
    code = Column(String, primary_key=True)
    code_system = Column(String, nullable=False)
    label = Column(String, nullable=False)
    value_number = Column(Float, nullable=False)
    unit = Column(String, nullable=False)


class Condition(Base):
    __tablename__ = "conditions"

    id = Column(String, primary_key=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    encounter_id = Column(String, ForeignKey("encounters.id"))
    code = Column(String, nullable=False)
    code_system = Column(String, nullable=False)
    label = Column(String, nullable=False)
    started_at = Column(DateTime, nullable=False)
    ended_at = Column(DateTime)


class Comment(Base):
    __tablename__ = "comments"

    id = Column(String, primary_key=True, default=new_id)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    text = Column(String, nullable=False)
    author = Column(String, nullable=False)
    author_role = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=new_id)
    name = Column(String, nullable=False, unique=True)
    role = Column(String, nullable=False)
    patient_id = Column(String, ForeignKey("patients.id"))
    api_key_hash = Column(String, nullable=False, unique=True)
