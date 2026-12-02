import csv
import logging
import os
import smtplib
from email.message import EmailMessage
import chromadb
import gspread
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.tools import tool
from groq import Groq

load_dotenv()

log = logging.getLogger("team")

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

DOCTOR_SCHEDULES = {
    "priya sharma": "Dr. Priya Sharma (General Medicine): Monday to Saturday, 9:00 AM to 1:00 PM.",
    "rajesh kumar": "Dr. Rajesh Kumar (Cardiology): Tuesday, Thursday, and Saturday, 2:00 PM to 6:00 PM.",
    "ananya iyer": "Dr. Ananya Iyer (Pediatrics): Monday to Friday, 10:00 AM to 4:00 PM."
}

CLINIC_FAQS = {
    "hours": "MediCare Health Clinic OPD is open Monday to Saturday from 8:00 AM to 8:00 PM, and Sunday from 9:00 AM to 1:00 PM for emergency first aid and scheduled procedures only.",
    "cancellation": "Rescheduling or cancellation is free with 100% refund up to 4 hours before the appointment. Cancellations within 4 hours incur a 50% fee.",
    "emergency": "MediCare OPD is an outpatient clinic. For severe chest pain, shortness of breath, acute trauma, or bleeding, report to the 24/7 Casualty unit or call 108/112 immediately.",
    "insurance": "Cashless insurance is accepted for approved daycare procedures with Star Health, HDFC ERGO, ICICI Lombard, and Care Health Insurance with prior pre-authorization.",
    "packages": "Comprehensive Health Checkup Package is Rs. 1,500 (CBC, Blood Sugar, Lipid Profile, Urine Routine, Physician Consultation). Senior Citizen Wellness Package is Rs. 2,200.",
    "payment": "We accept UPI, Debit/Credit Cards, Net Banking, and Cash at the clinic reception.",
    "walkin": "Walk-in patients are accepted subject to slot availability, while pre-booked appointments get first priority."
}

onnx_model_path = os.path.expanduser("~/.cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx/model.onnx")
faq_collection = None

if os.path.exists(onnx_model_path):
    os.makedirs("data", exist_ok=True)
    chroma_client = chromadb.PersistentClient(path="data/chroma")
    faq_collection = chroma_client.get_or_create_collection(name="medicare_clinic_faq")
    faq_collection.upsert(
        ids=list(CLINIC_FAQS.keys()),
        documents=list(CLINIC_FAQS.values())
    )

sheet = None
try:
    gc = gspread.service_account(filename="credentials.json")
    sheet = gc.open_by_key(os.environ["SHEET_ID"]).sheet1
except Exception:
    log.warning("Google Sheets unavailable at startup; CSV fallback active")

@tool
def check_doctor_schedule(doctor_name: str) -> str:
    """Check working days, consultation timings, and department for doctors at MediCare Health Clinic."""
    key = doctor_name.lower().strip()
    for name, info in DOCTOR_SCHEDULES.items():
        if name in key or key in name:
            return info
    return "MediCare has Dr. Priya Sharma (General Medicine), Dr. Rajesh Kumar (Cardiology), and Dr. Ananya Iyer (Pediatrics)."

@tool
def get_service_fee(service_name: str) -> str:
    """Check consultation charges and diagnostic package fees at MediCare Health Clinic."""
    fees = {
        "priya": "Dr. Priya Sharma (General Medicine) consultation fee: Rs. 500.",
        "general": "General Consultation: Rs. 500.",
        "rajesh": "Dr. Rajesh Kumar (Cardiology & ECG Review) consultation fee: Rs. 1,200.",
        "cardiology": "Cardiology Consultation & ECG Review: Rs. 1,200.",
        "ananya": "Dr. Ananya Iyer (Pediatrics) consultation fee: Rs. 800.",
        "pediatric": "Pediatric Consultation: Rs. 800.",
        "checkup": "Comprehensive Health Checkup Package: Rs. 1,500.",
        "senior": "Senior Citizen Wellness Package: Rs. 2,200."
    }
    key = service_name.lower().strip()
    for service, price in fees.items():
        if service in key:
            return price
    return "Consultation fees: General Medicine Rs. 500, Pediatrics Rs. 800, Cardiology Rs. 1,200. Health packages start from Rs. 1,500."

@tool
def search_clinic_faq(question: str) -> str:
    """Search MediCare Health Clinic policies and FAQs: timings, cancellation, emergency protocol, insurance, packages, and payment."""
    if faq_collection is not None:
        results = faq_collection.query(query_texts=[question], n_results=3)
        return "\n".join(results["documents"][0])
    words = set(question.lower().split())
    scored = []
    for key, text in CLINIC_FAQS.items():
        score = sum(1 for w in words if w in text.lower() or w in key)
        scored.append((score, text))
    scored.sort(key=lambda x: x[0], reverse=True)
    return "\n".join(item[1] for item in scored[:3])

def save_appointment_csv(appointment: dict, path: str = "data/appointments.csv") -> None:
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        fieldnames = ["booking_id", "patient_name", "doctor_name", "department", "date", "time", "fee"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(appointment)

def save_appointment(appointment: dict) -> None:
    row = [
        appointment["booking_id"],
        appointment["patient_name"],
        appointment["doctor_name"],
        appointment["department"],
        appointment["date"],
        appointment["time"],
        appointment["fee"]
    ]
    try:
        if sheet is None:
            raise RuntimeError("Sheet not initialized")
        sheet.append_row(row)
        log.info("sheets: row added for %s", appointment["patient_name"])
    except Exception:
        log.exception("Sheets failed; saved to CSV instead")
        save_appointment_csv(appointment)

def send_email(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = os.environ["GMAIL_ADDRESS"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"])
            server.send_message(msg)
        log.info("gmail: sent '%s'", subject)
    except Exception:
        log.exception("Email failed")
