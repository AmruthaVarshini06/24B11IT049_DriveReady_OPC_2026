import logging
import uuid
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log"), logging.StreamHandler()]
)

from team import graph

print("Type a patient message, or start with 'Owner:' for clinic announcements. 'quit' to stop.")
while True:
    msg = input("\n> ").strip()
    if msg.lower() == "quit":
        break
    if not msg:
        continue
    config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
    try:
        result = graph.invoke({"message": msg, "done": []}, config)
        if "__interrupt__" in result:
            appt = result["__interrupt__"][0].value["appointment"]
            print(
                f"\nOWNER, approve? {appt['patient_name']} · {appt['doctor_name']} "
                f"({appt['department']}) · {appt['date']} at {appt['time']} · Rs. {appt['fee']}"
            )
            answer = input("yes / no: ").strip()
            result = graph.invoke(Command(resume=answer), config)
        print("MediCare Bot:", result["reply"])
    except GraphRecursionError:
        print("MediCare Bot: Sorry, that took longer than expected. Our clinic coordinator will call you personally.")
    except Exception:
        logging.getLogger("team").exception("error")
        print("MediCare Bot: Sorry, something went wrong. Please try again.")
