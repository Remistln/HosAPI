import json
from datetime import date, datetime, timezone
from pathlib import Path

from app.database import Base, SessionLocal, engine
from app.models import Condition, Encounter, Observation, ObservationComponent, Patient, User
from app.security import hash_key

DEMO_USERS = [
    ["Dr Martin", "clinician", None, "f822dfdb2ad702b0adf313aec02b59bc"],
    ["Alice Data", "data_manager", None, "88389918addc136d8889fdcd5309122f"],
    ["Keisha Kris", "patient", "00607762-6d48-45f6-b6fb-fe4c8abae329", "e19ac13c8963d85f729508df8f577f89"],
    ["Nora Stats", "data_analyst", None, "88e8070c6054b5672680995bc9b8d049"],
    ["Hedy Wuckert", "patient", "434b1ea6-26c5-4e88-8a46-23cb2b3b830f", "6a69d2c882556d250dd0329f46d2fdeb"],
]


def to_utc(text):
    if text is None:
        return None
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def get_id(reference):
    return reference["reference"].replace("urn:uuid:", "")


def make_patient(data):
    name = data["name"][0]
    return Patient(
        id=data["id"],
        family_name=name["family"],
        given_name=" ".join(name["given"]),
        gender=data["gender"],
        birth_date=date.fromisoformat(data["birthDate"]),
        deceased_at=to_utc(data.get("deceasedDateTime")),
        created_by="data_import",
        created_by_role="data_manager",
    )


def make_encounter(data):
    coding = data["type"][0]["coding"][0]
    return Encounter(
        id=data["id"],
        patient_id=get_id(data["subject"]),
        code=coding["code"],
        code_system=coding["system"],
        label=coding["display"],
        started_at=to_utc(data["period"]["start"]),
        ended_at=to_utc(data["period"].get("end")),
    )


def make_observation(data):
    coding = data["code"]["coding"][0]
    observation = Observation(
        id=data["id"],
        patient_id=get_id(data["subject"]),
        encounter_id=get_id(data["encounter"]),
        code=coding["code"],
        code_system=coding["system"],
        label=coding["display"],
        observed_at=to_utc(data["effectiveDateTime"]),
    )
    if "valueQuantity" in data:
        observation.value_number = data["valueQuantity"]["value"]
        observation.unit = data["valueQuantity"]["unit"]
    elif "valueCodeableConcept" in data:
        observation.value_text = data["valueCodeableConcept"]["coding"][0]["display"]
    elif "valueString" in data:
        observation.value_text = data["valueString"]
    return observation


def make_component(observation_id, data):
    coding = data["code"]["coding"][0]
    return ObservationComponent(
        observation_id=observation_id,
        code=coding["code"],
        code_system=coding["system"],
        label=coding["display"],
        value_number=data["valueQuantity"]["value"],
        unit=data["valueQuantity"]["unit"],
    )


def make_condition(data):
    coding = data["code"]["coding"][0]
    return Condition(
        id=data["id"],
        patient_id=get_id(data["subject"]),
        encounter_id=get_id(data["encounter"]),
        code=coding["code"],
        code_system=coding["system"],
        label=coding["display"],
        started_at=to_utc(data["onsetDateTime"]),
        ended_at=to_utc(data.get("abatementDateTime")),
    )


def read_file(path):
    bundle = json.loads(path.read_text(encoding="utf-8"))
    patients = []
    encounters = []
    observations = []
    components = []
    conditions = []
    for entry in bundle["entry"]:
        data = entry["resource"]
        if data["resourceType"] == "Patient":
            patients.append(make_patient(data))
        elif data["resourceType"] == "Encounter":
            encounters.append(make_encounter(data))
        elif data["resourceType"] == "Condition":
            conditions.append(make_condition(data))
        elif data["resourceType"] == "Observation":
            observations.append(make_observation(data))
            for component in data.get("component", []):
                components.append(make_component(data["id"], component))
    return [patients, encounters, observations, components, conditions]


def fill_database(session):
    for path in Path("data").glob("*.json"):
        try:
            tables = read_file(path)
        except Exception as error:
            print("Skipped", path.name, repr(error))
            continue
        for rows in tables:
            session.add_all(rows)
            session.flush()
    session.commit()


def create_demo_users(session):
    for name, role, patient_id, key in DEMO_USERS:
        if session.query(User).filter(User.name == name).first() is not None:
            continue
        if patient_id is not None and session.get(Patient, patient_id) is None:
            continue
        user = User(name=name, role=role, patient_id=patient_id, api_key_hash=hash_key(key))
        session.add(user)
        print("Demo user created:", name)
    session.commit()


def prepare_database():
    Base.metadata.create_all(engine)
    session = SessionLocal()
    if session.query(Patient).first() is None:
        print("Empty database, the datas are loading")
        fill_database(session)
        print("Patients loaded:", session.query(Patient).count())
    else:
        print("Database already filled")
    create_demo_users(session)
    session.close()
