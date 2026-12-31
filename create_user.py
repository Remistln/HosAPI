import sys

from app.database import Base, SessionLocal, engine
from app.models import Patient, User
from app.security import hash_key, new_key

ROLES = ["clinician", "patient", "data_manager", "data_analyst"]


def main():
    if len(sys.argv) < 3:
        print("Usage: python create_user.py NAME ROLE [PATIENT_ID]")
        return

    name = sys.argv[1]
    role = sys.argv[2]
    patient_id = None
    if len(sys.argv) > 3:
        patient_id = sys.argv[3]

    if role not in ROLES:
        print("ROLE must be clinician, patient, data_manager or data_analyst")
        return
    if role == "patient" and patient_id is None:
        print("A patient user needs a PATIENT_ID")
        return
    if role != "patient" and patient_id is not None:
        print("Only a patient user can have a PATIENT_ID")
        return

    Base.metadata.create_all(engine)
    session = SessionLocal()

    if session.query(User).filter(User.name == name).first() is not None:
        print("This name is already used")
    elif patient_id is not None and session.get(Patient, patient_id) is None:
        print("Patient not found")
    else:
        key = new_key()
        user = User(name=name, role=role, patient_id=patient_id, api_key_hash=hash_key(key))
        session.add(user)
        session.commit()
        print("User created:", name, "(" + role + ")")
        print("API key (shown only once):", key)

    session.close()


if __name__ == "__main__":
    main()
