from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PatientCreate(BaseModel):
    family_name: str = Field(min_length=1)
    given_name: str = Field(min_length=1)
    gender: Literal["male", "female", "other", "unknown"]
    birth_date: date


class CommentCreate(BaseModel):
    text: str = Field(min_length=1)


class PatientOut(BaseModel):
    id: str
    family_name: str
    given_name: str
    gender: str
    birth_date: date
    deceased_at: datetime | None
    created_by: str
    created_by_role: str
    created_at: datetime

    class Config:
        from_attributes = True


class ConditionOut(BaseModel):
    id: str
    encounter_id: str | None
    code: str
    code_system: str
    label: str
    started_at: datetime
    ended_at: datetime | None

    class Config:
        from_attributes = True


class PatientSummary(PatientOut):
    conditions: list[ConditionOut]


class EncounterOut(BaseModel):
    id: str
    code: str
    code_system: str
    label: str
    started_at: datetime
    ended_at: datetime | None

    class Config:
        from_attributes = True


class ComponentOut(BaseModel):
    code: str
    code_system: str
    label: str
    value_number: float
    unit: str

    class Config:
        from_attributes = True


class ObservationOut(BaseModel):
    id: str
    encounter_id: str | None
    code: str
    code_system: str
    label: str
    observed_at: datetime
    value_number: float | None
    unit: str | None
    value_text: str | None
    components: list[ComponentOut]

    class Config:
        from_attributes = True


class CommentOut(BaseModel):
    id: str
    patient_id: str
    text: str
    author: str
    author_role: str
    created_at: datetime

    class Config:
        from_attributes = True


class AnonymousPatientOut(BaseModel):
    patient: str
    gender: str
    age_group: str
    deceased: bool


class AnonymousComponentOut(BaseModel):
    code: str
    label: str
    value_number: float
    unit: str


class AnonymousObservationOut(BaseModel):
    patient: str
    code: str
    label: str
    month: str
    value_number: float | None
    unit: str | None
    value_text: str | None
    components: list[AnonymousComponentOut]


class AnonymousConditionOut(BaseModel):
    patient: str
    code: str
    label: str
    start_month: str
    end_month: str | None
