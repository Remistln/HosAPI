from fastapi import FastAPI

from app.load_data import prepare_database

prepare_database()

app = FastAPI(title="HosAPI", description="Hospital EHR data service")
