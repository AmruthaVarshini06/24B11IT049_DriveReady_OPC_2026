import uuid
from langgraph.types import Command
from graph import graph

while True:
    msg = input("\nPatient (or 'quit'): ").strip()
    if msg.lower() == "quit":
        break
    if not msg:
        continue
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        result = graph.invoke({"message": msg}, config)
        if "__interrupt__" in result:
            appt = result["__interrupt__"][0].value["appointment"]
            print(f"\n[CLINIC ADMIN APPROVAL REQUIRED]")
            print(f"Patient: {appt['patient_name']}")
            print(f"Doctor:  {appt['doctor_name']} ({appt['department']})")
            print(f"Date:    {appt['date']}")
            print(f"Time:    {appt['time']}")
            print(f"Fee:     Rs. {appt['fee']}")
            answer = input("\nApprove appointment? (yes / no): ").strip()
            result = graph.invoke(Command(resume=answer), config)
        print("\nMediCare Bot:", result["reply"])
    except Exception as e:
        print("\nMediCare Bot: Sorry, I could not process that appointment request. Please include patient name, doctor, date, and preferred time.")