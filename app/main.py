from datetime import date

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import APIKeyHeader

from app.database import get_db
from app.load_data import prepare_database
from app.models import Comment, Condition, Encounter, Observation, Patient, User
from app.schemas import (
    AnonymousConditionOut,
    AnonymousObservationOut,
    AnonymousPatientOut,
    CommentCreate,
    CommentOut,
    EncounterOut,
    ObservationOut,
    PatientCreate,
    PatientOut,
    PatientSummary,
)
from app.security import hash_key, make_pseudonym

prepare_database()

api_key_header = APIKeyHeader(name="Api-Key", auto_error=False)

ERRORS = {
    401: {"description": "Missing or unknown API key"},
    403: {"description": "This role is not allowed to do this"},
}
PATIENT_ERRORS = {
    401: {"description": "Missing or unknown API key"},
    403: {"description": "This role is not allowed to do this"},
    404: {"description": "Patient not found"},
}

app = FastAPI(
    title="HosAPI",
    description="Hospital data service. Every request needs an \"Api-Key\" header. The key identifies the user and their role (clinician, patient, data_manager or data_analyst). A patient can only read their own record. Clinical data can never be modified or deleted, only comments can be added and all dates and times are in UTC",
)


def get_user(api_key=Depends(api_key_header), db=Depends(get_db)):
    if not api_key:
        raise HTTPException(401, "Api-Key is missing")
    user = db.query(User).filter(User.api_key_hash == hash_key(api_key)).first()
    if user is None:
        raise HTTPException(401, "Unknown API key")
    return user


def check_role(user, allowed_roles):
    if user.role not in allowed_roles:
        raise HTTPException(403, "Your role is not allowed to do this")


def find_patient(patient_id, db):
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(404, "Patient not found")
    return patient


def read_patient(patient_id, user, db):
    check_role(user, ["clinician", "patient", "data_manager"])
    if user.role == "patient" and user.patient_id != patient_id:
        raise HTTPException(403, "You can only see your own record")
    return find_patient(patient_id, db)


@app.get(
    "/patients",
    response_model=list[PatientOut],
    responses=ERRORS,
    tags=["Patients"],
    summary="List patients",
    description="Returns all patients sorted by name, allowed for clinicians and data managers",
)
def list_patients(user=Depends(get_user), db=Depends(get_db)):
    check_role(user, ["clinician", "data_manager"])
    return db.query(Patient).order_by(Patient.family_name, Patient.given_name).all()


@app.post(
    "/patients",
    response_model=PatientOut,
    status_code=201,
    responses=ERRORS,
    tags=["Patients"],
    summary="Register a new patient",
    description="The server generates the id and records who added the patient allowed for data managers only",
)
def add_patient(data: PatientCreate, user=Depends(get_user), db=Depends(get_db)):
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
        created_by=user.name,
        created_by_role=user.role,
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
    description="Returns the patient's identity and diagnoses, patients can only see their own record",
)
def get_patient(patient_id, user=Depends(get_user), db=Depends(get_db)):
    return read_patient(patient_id, user, db)


@app.get(
    "/patients/{patient_id}/encounters",
    response_model=list[EncounterOut],
    responses=PATIENT_ERRORS,
    tags=["Clinical data"],
    summary="List the encounters of a patient",
    description="Returns visits and stays (oldest first), patients can only see their own record",
)
def list_encounters(patient_id, user=Depends(get_user), db=Depends(get_db)):
    read_patient(patient_id, user, db)
    query = db.query(Encounter).filter(Encounter.patient_id == patient_id)
    return query.order_by(Encounter.started_at).all()


@app.get(
    "/patients/{patient_id}/observations",
    response_model=list[ObservationOut],
    responses=PATIENT_ERRORS,
    tags=["Clinical data"],
    summary="List the observations of a patient",
    description="Returns measurements (oldest first), use \"code\" to keep only one LOINC code, patients can only see their own record",
)
def list_observations(
    patient_id,
    code=None,
    user=Depends(get_user),
    db=Depends(get_db),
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
    description="Returns comments (oldest first), patients can only see their own record",
)
def list_comments(patient_id, user=Depends(get_user), db=Depends(get_db)):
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
    description="The author, role and date are saved with the comment, which can never be modified or deleted, allowed for clinicians only",
)
def add_comment(
    patient_id,
    data: CommentCreate,
    user=Depends(get_user),
    db=Depends(get_db),
):
    check_role(user, ["clinician"])
    find_patient(patient_id, db)
    if data.text.strip() == "":
        raise HTTPException(422, "text cannot be empty")
    comment = Comment(
        patient_id=patient_id,
        text=data.text,
        author=user.name,
        author_role=user.role,
    )
    db.add(comment)
    db.commit()
    return comment


def get_age_group(birth_date, deceased_at):
    end = date.today()
    if deceased_at is not None:
        end = deceased_at.date()
    age = end.year - birth_date.year
    if (end.month, end.day) < (birth_date.month, birth_date.day):
        age = age - 1
    if age >= 90:
        return "90+"
    start = age // 10 * 10
    return str(start) + "-" + str(start + 9)


def get_month(value):
    if value is None:
        return None
    return value.strftime("%Y-%m")


@app.get(
    "/analytics/patients",
    response_model=list[AnonymousPatientOut],
    responses=ERRORS,
    tags=["Analytics"],
    summary="List anonymized patients",
    description="Returns one row per patient without name or birth date: a pseudonym, the gender, a 10-year age group and whether the patient is deceased"
    "Allowed for data analysts only.",
)
def list_anonymous_patients(user=Depends(get_user), db=Depends(get_db)):
    check_role(user, ["data_analyst"])
    result = []
    for patient in db.query(Patient).all():
        row = {
            "patient": make_pseudonym(patient.id),
            "gender": patient.gender,
            "age_group": get_age_group(patient.birth_date, patient.deceased_at),
            "deceased": patient.deceased_at is not None,
        }
        result.append(row)
    result.sort(key=lambda row: row["patient"])
    return result


@app.get(
    "/analytics/observations",
    response_model=list[AnonymousObservationOut],
    responses=ERRORS,
    tags=["Analytics"],
    summary="List anonymized observations for one code",
    description="Returns all the measurements of one LOINC code, patients are replaced by a pseudonym and dates are reduced to the month, allowed for data analysts only",
)
def list_anonymous_observations(code, user=Depends(get_user), db=Depends(get_db)):
    check_role(user, ["data_analyst"])
    result = []
    for observation in db.query(Observation).filter(Observation.code == code).all():
        components = []
        for component in observation.components:
            components.append(
                {
                    "code": component.code,
                    "label": component.label,
                    "value_number": component.value_number,
                    "unit": component.unit,
                }
            )
        row = {
            "patient": make_pseudonym(observation.patient_id),
            "code": observation.code,
            "label": observation.label,
            "month": get_month(observation.observed_at),
            "value_number": observation.value_number,
            "unit": observation.unit,
            "value_text": observation.value_text,
            "components": components,
        }
        result.append(row)
    result.sort(key=lambda row: (row["month"], row["patient"]))
    return result


@app.get(
    "/analytics/conditions",
    response_model=list[AnonymousConditionOut],
    responses=ERRORS,
    tags=["Analytics"],
    summary="List anonymized diagnoses",
    description="Returns all the diagnoses, patients are replaced by a pseudonym and dates are reduced to the month. Use `code` to keep only one SNOMED CT code, allowed for data analysts only",
)
def list_anonymous_conditions(code=None, user=Depends(get_user), db=Depends(get_db)):
    check_role(user, ["data_analyst"])
    query = db.query(Condition)
    if code is not None:
        query = query.filter(Condition.code == code)
    result = []
    for condition in query.all():
        row = {
            "patient": make_pseudonym(condition.patient_id),
            "code": condition.code,
            "label": condition.label,
            "start_month": get_month(condition.started_at),
            "end_month": get_month(condition.ended_at),
        }
        result.append(row)
    result.sort(key=lambda row: (row["start_month"], row["patient"]))
    return result
