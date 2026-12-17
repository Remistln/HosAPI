import json
from datetime import date, datetime, timezone
from pathlib import Path

from app.database import Base, SessionLocal, engine
from app.models import Condition, Encounter, Observation, ObservationComponent, Patient


def to_utc(text):
    if text is None:
        return None
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def get_id(reference):
    return reference["reference"].replace("urn:uuid:", "")


def get_code(data):
    coding = data["coding"][0]
    return {"code": coding["code"], "code_system": coding["system"], "label": coding["display"]}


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
    return Encounter(
        id=data["id"],
        patient_id=get_id(data["subject"]),
        started_at=to_utc(data["period"]["start"]),
        ended_at=to_utc(data["period"].get("end")),
        **get_code(data["type"][0]),
    )


def make_observation(data):
    observation = Observation(
        id=data["id"],
        patient_id=get_id(data["subject"]),
        encounter_id=get_id(data["encounter"]),
        observed_at=to_utc(data["effectiveDateTime"]),
        **get_code(data["code"]),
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
    return ObservationComponent(
        observation_id=observation_id,
        value_number=data["valueQuantity"]["value"],
        unit=data["valueQuantity"]["unit"],
        **get_code(data["code"]),
    )


def make_condition(data):
    return Condition(
        id=data["id"],
        patient_id=get_id(data["subject"]),
        encounter_id=get_id(data["encounter"]),
        started_at=to_utc(data["onsetDateTime"]),
        ended_at=to_utc(data.get("abatementDateTime")),
        **get_code(data["code"]),
    )


def read_file(path):
    bundle = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for entry in bundle["entry"]:
        data = entry["resource"]
        if data["resourceType"] == "Patient":
            rows.append(make_patient(data))
        elif data["resourceType"] == "Encounter":
            rows.append(make_encounter(data))
        elif data["resourceType"] == "Condition":
            rows.append(make_condition(data))
        elif data["resourceType"] == "Observation":
            rows.append(make_observation(data))
            for component in data.get("component", []):
                rows.append(make_component(data["id"], component))
    return rows


def fill_database(session):
    for path in Path("data").glob("*.json"):
        try:
            rows = read_file(path)
        except Exception as error:
            print("Skipped", path.name, repr(error))
            continue
        session.bulk_save_objects(rows)
    session.commit()


def prepare_database():
    Base.metadata.create_all(engine)
    session = SessionLocal()
    if session.query(Patient).first() is None:
        print("Empty database, loading the data...")
        fill_database(session)
        print("Patients loaded:", session.query(Patient).count())
    else:
        print("Database already filled")
    session.close()
