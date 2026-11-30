import csv
import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

groq_raw = Groq(api_key=api_key)
available_models = [m.id for m in groq_raw.models.list().data]

chosen_model = None
for candidate in ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant", "llama3-8b-8192"]:
    if candidate in available_models:
        chosen_model = candidate
        break

if not chosen_model and available_models:
    chosen_model = available_models[0]

llm = ChatGroq(
    groq_api_key=api_key,
    model_name=chosen_model,
    temperature=0.0
)

DOCTOR_FEES = {
    "Dr. Priya Sharma": 500,
    "Dr. Rajesh Kumar": 1200,
    "Dr. Ananya Iyer": 800
}

DOCTOR_DEPARTMENTS = {
    "Dr. Priya Sharma": "General Medicine",
    "Dr. Rajesh Kumar": "Cardiology",
    "Dr. Ananya Iyer": "Pediatrics"
}

def save_appointment(appointment: dict, path: str = "data/appointments.csv") -> None:
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        fieldnames = ["booking_id", "patient_name", "doctor_name", "department", "date", "time", "fee"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(appointment)