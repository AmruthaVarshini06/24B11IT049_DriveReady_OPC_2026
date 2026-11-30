import random
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, DOCTOR_FEES, DOCTOR_DEPARTMENTS, save_appointment

class Appointment(BaseModel):
    patient_name: str = Field(description="Patient's first and last name")
    doctor_name: Literal["Dr. Priya Sharma", "Dr. Rajesh Kumar", "Dr. Ananya Iyer"] = Field(description="Assigned doctor")
    department: Literal["General Medicine", "Cardiology", "Pediatrics"] = Field(description="Medical department")
    date: str = Field(description="Appointment date requested by the patient")
    time: str = Field(description="Preferred appointment time slot")

class ClinicState(TypedDict, total=False):
    message: str
    appointment: dict
    approved: bool
    reply: str

extractor = llm.with_structured_output(Appointment)

def reception(state: ClinicState) -> dict:
    appt = extractor.invoke(state["message"])
    appt_dict = appt.model_dump()
    appt_dict["fee"] = DOCTOR_FEES.get(appt.doctor_name, 500)
    return {"appointment": appt_dict}

def admin_approval(state: ClinicState) -> dict:
    decision = interrupt({
        "question": "Approve this clinic appointment?",
        "appointment": state["appointment"]
    })
    return {"approved": str(decision).strip().lower() in ("yes", "y")}

def operations(state: ClinicState) -> dict:
    appt = state["appointment"]
    booking_id = f"MC-{random.randint(1000, 9999)}"
    record = {**appt, "booking_id": booking_id}
    save_appointment(record)
    return {
        "reply": f"Appointment Confirmed! Booking ID: {booking_id}. Patient: {appt['patient_name']}, Doctor: {appt['doctor_name']} ({appt['department']}), Date: {appt['date']}, Time: {appt['time']}, Consultation Fee: Rs. {appt['fee']}."
    }

def decline(state: ClinicState) -> dict:
    appt = state.get("appointment", {})
    patient = appt.get("patient_name", "Patient")
    return {
        "reply": f"Notice for {patient}: Your requested appointment could not be confirmed by clinic administration at this time. A clinic care coordinator will call you to reschedule."
    }

def after_approval(state: ClinicState) -> str:
    return "operations" if state.get("approved") else "decline"

builder = StateGraph(ClinicState)
builder.add_node("reception", reception)
builder.add_node("admin_approval", admin_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)
builder.add_edge(START, "reception")
builder.add_edge("reception", "admin_approval")
builder.add_conditional_edges("admin_approval", after_approval, {
    "operations": "operations",
    "decline": "decline"
})
builder.add_edge("operations", END)
builder.add_edge("decline", END)

graph = builder.compile(checkpointer=InMemorySaver())