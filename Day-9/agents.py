import logging
import os
import random
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import (
    llm,
    DOCTOR_FEES,
    check_doctor_schedule,
    get_service_fee,
    search_clinic_faq,
    save_appointment,
    send_email
)

log = logging.getLogger("team")

class Appointment(BaseModel):
    patient_name: str = Field(description="Patient's full name")
    doctor_name: Literal["Dr. Priya Sharma", "Dr. Rajesh Kumar", "Dr. Ananya Iyer"] = Field(description="Assigned doctor")
    department: Literal["General Medicine", "Cardiology", "Pediatrics"] = Field(description="Medical department")
    date: str = Field(description="Appointment date requested by the patient")
    time: str = Field(description="Preferred appointment time slot")

class AppointmentCheck(BaseModel):
    complete: bool = Field(description="True only if patient_name, doctor_name, date, and time are ALL provided")
    appointment: Optional[Appointment] = Field(default=None, description="Fill only when complete is true")

RECEPTION_PROMPT = """You are Reception & Patient Support for MediCare Health Clinic.
Use check_doctor_schedule, get_service_fee, and search_clinic_faq; never guess fees, timings, or policies.
If the patient wants to book an appointment, make sure you have patient_name, doctor_name, date, and time; ask for anything missing.
When an appointment request is complete, state the consultation fee and tell the patient that clinic administration will confirm it. Under 60 words."""

reception_agent = create_agent(
    model=llm,
    tools=[check_doctor_schedule, get_service_fee, search_clinic_faq],
    system_prompt=RECEPTION_PROMPT
)
checker = llm.with_structured_output(AppointmentCheck)

def reception(state: dict) -> dict:
    result = reception_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {
        "reply": result["messages"][-1].content,
        "done": state.get("done", []) + ["reception"]
    }
    check = checker.invoke(state["message"])
    if check.complete and check.appointment:
        appt = check.appointment.model_dump()
        appt["fee"] = DOCTOR_FEES.get(appt["doctor_name"], 500)
        update["appointment"] = appt
    log.info("reception: appointment=%s", update.get("appointment"))
    return update

def marketing(state: dict) -> dict:
    post = llm.invoke([
        (
            "system",
            "You write short, trustworthy patient awareness and health campaign posts for MediCare Health Clinic. "
            "Under 45 words. Never invent discounts, fees, or medical claims not given by the owner."
        ),
        ("human", state["message"])
    ]).content
    log.info("marketing: draft post written")
    return {
        "post": post,
        "reply": "Draft clinic post for owner review:\n" + post,
        "done": state.get("done", []) + ["marketing"]
    }

def admin_approval(state: dict) -> dict:
    decision = interrupt({
        "question": "Approve this clinic appointment?",
        "appointment": state["appointment"]
    })
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("admin_approval: approved=%s", approved)
    return {"approved": approved}

def operations(state: dict) -> dict:
    appt = state["appointment"]
    booking_id = f"MC-{random.randint(1000, 9999)}"
    record = {**appt, "booking_id": booking_id}
    save_appointment(record)
    receipt = (
        f"RECEIPT · MediCare Health Clinic\n"
        f"Booking ID: {booking_id}\n"
        f"Patient: {appt['patient_name']} · {appt['doctor_name']} ({appt['department']})\n"
        f"Slot: {appt['date']} at {appt['time']}\n"
        f"Consultation Fee: Rs. {appt['fee']}"
    )
    owner_email = os.environ.get("OWNER_EMAIL")
    if owner_email:
        send_email(owner_email, f"Appointment Receipt: {appt['patient_name']} · Rs. {appt['fee']}", receipt)
    log.info("operations: saved %s and issued receipt Rs %s", booking_id, appt["fee"])
    return {
        "receipt": receipt,
        "reply": f"Appointment Confirmed, {appt['patient_name']}!\n{receipt}",
        "done": state.get("done", []) + ["operations"]
    }

def decline(state: dict) -> dict:
    log.info("decline: clinic admin said no")
    return {
        "reply": "Your requested appointment could not be confirmed at this time. A clinic care coordinator will call you shortly to reschedule."
    }
