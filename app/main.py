from datetime import date

from fastapi import Depends, FastAPI, Header, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.load_data import prepare_database
from app.models import Comment, Encounter, Observation, Patient
from app.schemas import (
    CommentCreate,
    CommentOut,
    EncounterOut,
    ObservationOut,
    PatientCreate,
    PatientOut,
    PatientSummary,
)

prepare_database()

ROLES = ["clinician", "patient", "data_manager"]

ERRORS = {
    401: {"description": "Missing user id, or missing or unknown role"},
    403: {"description": "This role is not allowed to do this"},
}
PATIENT_ERRORS = {
    401: {"description": "Missing user id, or missing or unknown role"},
    403: {"description": "This role is not allowed to do this"},
    404: {"description": "Patient not found"},
}

app = FastAPI(
    title="HosAPI",
    description="Hospital EHR data service. Every request needs two headers: "
    "`X-Role` (clinician, patient or data_manager) and `X-User-Id`. "
    "For a patient, `X-User-Id` is their own patient id. "
    "Clinical data can never be modified or deleted, only comments can be added. "
    "All dates and times are in UTC.",
)


def get_user(x_role: str | None = Header(None), x_user_id: str | None = Header(None)):
    if x_role not in ROLES:
        raise HTTPException(401, "X-Role must be clinician, patient or data_manager")
    if not x_user_id:
        raise HTTPException(401, "X-User-Id is missing")
    return {"role": x_role, "id": x_user_id}


def check_role(user, allowed_roles):
    if user["role"] not in allowed_roles:
        raise HTTPException(403, "Your role is not allowed to do this")


def find_patient(patient_id, db):
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(404, "Patient not found")
    return patient


def read_patient(patient_id, user, db):
    if user["role"] == "patient" and user["id"] != patient_id:
        raise HTTPException(403, "You can only see your own record")
    return find_patient(patient_id, db)


@app.get(
    "/patients",
    response_model=list[PatientOut],
    responses=ERRORS,
    tags=["Patients"],
    summary="List patients",
    description="Returns all patients sorted by name. Allowed for clinicians and data managers.",
)
def list_patients(user=Depends(get_user), db: Session = Depends(get_db)):
    check_role(user, ["clinician", "data_manager"])
    return db.query(Patient).order_by(Patient.family_name, Patient.given_name).all()


@app.post(
    "/patients",
    response_model=PatientOut,
    status_code=201,
    responses=ERRORS,
    tags=["Patients"],
    summary="Register a new patient",
    description="The server generates the id and records who added the patient. "
    "Allowed for data managers only.",
)
def add_patient(data: PatientCreate, user=Depends(get_user), db: Session = Depends(get_db)):
    check_role(user, ["data_manager"])
    if data.family_name.strip() == "" or data.given_name.strip() == "":
        raise HTTPException(422, "family_name and given_name cannot be empty")
    if data.birth_date > date.today():
        raise HTTPException(422, "birth_date cannot be in the future")
    patient = Patient(
        family_name=data.family_name,
        given_name=data.given_name,
        gender=data.gender,
        birth_date=data.birth_date,
        created_by=user["id"],
        created_by_role=user["role"],
    )
    db.add(patient)
    db.commit()
    return patient


@app.get(
    "/patients/{patient_id}",
    response_model=PatientSummary,
    responses=PATIENT_ERRORS,
    tags=["Patients"],
    summary="Get a patient summary",
    description="Returns the patient's identity and diagnoses. Patients can only see their own record.",
)
def get_patient(patient_id: str, user=Depends(get_user), db: Session = Depends(get_db)):
    return read_patient(patient_id, user, db)


@app.get(
    "/patients/{patient_id}/encounters",
    response_model=list[EncounterOut],
    responses=PATIENT_ERRORS,
    tags=["Clinical data"],
    summary="List the encounters of a patient",
    description="Returns visits and stays, oldest first. Patients can only see their own record.",
)
def list_encounters(patient_id: str, user=Depends(get_user), db: Session = Depends(get_db)):
    read_patient(patient_id, user, db)
    query = db.query(Encounter).filter(Encounter.patient_id == patient_id)
    return query.order_by(Encounter.started_at).all()


@app.get(
    "/patients/{patient_id}/observations",
    response_model=list[ObservationOut],
    responses=PATIENT_ERRORS,
    tags=["Clinical data"],
    summary="List the observations of a patient",
    description="Returns measurements, oldest first. Use `code` to keep only one LOINC code, "
    "for example 8302-2 for body height. Patients can only see their own record.",
)
def list_observations(
    patient_id: str,
    code: str | None = None,
    user=Depends(get_user),
    db: Session = Depends(get_db),
):
    read_patient(patient_id, user, db)
    query = db.query(Observation).filter(Observation.patient_id == patient_id)
    if code is not None:
        query = query.filter(Observation.code == code)
    return query.order_by(Observation.observed_at).all()


@app.get(
    "/patients/{patient_id}/comments",
    response_model=list[CommentOut],
    responses=PATIENT_ERRORS,
    tags=["Comments"],
    summary="List the comments on a patient's record",
    description="Returns comments, oldest first. Patients can only see their own record.",
)
def list_comments(patient_id: str, user=Depends(get_user), db: Session = Depends(get_db)):
    read_patient(patient_id, user, db)
    query = db.query(Comment).filter(Comment.patient_id == patient_id)
    return query.order_by(Comment.created_at).all()


@app.post(
    "/patients/{patient_id}/comments",
    response_model=CommentOut,
    status_code=201,
    responses=PATIENT_ERRORS,
    tags=["Comments"],
    summary="Add a comment to a patient's record",
    description="The author, role and date are saved with the comment, which can never be "
    "modified or deleted. Allowed for clinicians only.",
)
def add_comment(
    patient_id: str,
    data: CommentCreate,
    user=Depends(get_user),
    db: Session = Depends(get_db),
):
    check_role(user, ["clinician"])
    find_patient(patient_id, db)
    if data.text.strip() == "":
        raise HTTPException(422, "text cannot be empty")
    comment = Comment(
        patient_id=patient_id,
        text=data.text,
        author=user["id"],
        author_role=user["role"],
    )
    db.add(comment)
    db.commit()
    return comment
