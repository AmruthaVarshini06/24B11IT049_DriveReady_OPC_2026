# OPC_Day-7: Multi-Agent Hand-Off & Human-in-the-Loop Admin Approval for MediCare Health Clinic

This project implements a multi-agent hand-off architecture with a **Human-in-the-Loop (HITL)** approval checkpoint for **MediCare Health Clinic**. It transitions the agent from interactive notebooks to a structured, modular **VS Code** project with a dedicated virtual environment, environment secrets management, and persistent local storage.

---

## 1. System Architecture & Approval Graph

In high-stakes domains like healthcare, AI must never make irreversible commitments (such as finalizing clinic appointments or doctor schedules) without human authorization. The graph topology strictly enforces this rule:

```
                  ┌─────────────┐
                  │    START    │
                  └──────┬──────┘
                         │
                         ▼
                  ┌─────────────┐
                  │  reception  │  ◄── [Role 1: Intake & Triage]
                  └──────┬──────┘      Validates patient info & calculates fee
                         │
                         ▼
                  ┌─────────────┐
                  │admin_approval│ ◄── [Human-in-the-Loop Checkpoint]
                  └──────┬──────┘      interrupt() pauses graph; waits for Admin
                         │
              (Admin decision: yes / no)
                         │
               ┌─────────┴─────────┐
          yes  │                   │  no
               ▼                   ▼
        ┌─────────────┐     ┌─────────────┐
        │ operations  │     │   decline   │
        └──────┬──────┘     └──────┬──────┘
       Appends to CSV       Polite reschedule
       & issues Booking ID  notice; NO save
               │                   │
               └─────────┬─────────┘
                         ▼
                  ┌─────────────┐
                  │     END     │
                  └─────────────┘
```

### Core Design Principles:

1. **Role Separation (Hand-Off through State)**:
   - **Reception (Intake)**: Parses unstructured patient requests into a typed `Appointment` Pydantic model and attaches the correct consultation fee.
   - **Clinic Admin / Doctor**: Receives a standardized, human-readable draft summary with all essential decision parameters (Patient, Doctor, Department, Date, Time, Fee).
   - **Operations**: Runs *only* after approval to assign a verified Booking ID (`MC-XXXX`) and write to `data/appointments.csv`.
   - **Decline**: Handles rejections cleanly without corrupting the appointment registry.

2. **Stateful Checkpointing & Interrupts**:
   - Uses `interrupt(...)` from `langgraph.types` to pause execution and yield control to the calling application.
   - Compiles with `InMemorySaver()` so that the paused state is preserved under a unique session `thread_id`.
   - Resumes cleanly via `graph.invoke(Command(resume=answer), config)` without re-running earlier steps.

3. **Structural Safety Guarantee**:
   - The graph topology contains **no direct edge** from `reception` to `operations`. It is physically impossible for the LLM to book an appointment without passing through `admin_approval`.

---

## 2. VS Code Project Structure

```
my-ai-workforce/
├── app.py              # Main terminal application (runs: python app.py)
├── graph.py            # LangGraph state, nodes, edges & approval logic
├── tools.py            # LLM initialization, fee lookup & CSV storage
├── requirements.txt    # Project package dependencies
├── .env                # Secret environment variables (GROQ_API_KEY)
├── .gitignore          # Prevents .env, .venv, and CSV files from leaking
└── data/
    └── appointments.csv # Verified appointments saved upon approval
```

---

## 3. How to Run

### In VS Code (Terminal):

1. **Open Project Folder**:
   Open `my-ai-workforce` in VS Code (`File` ➔ `Open Folder`).

2. **Set Up Virtual Environment & Dependencies**:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Mac / Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Configure Environment Secrets**:
   Create a `.env` file in the project root:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

4. **Run the Application**:
   ```bash
   python app.py
   ```

---

## 4. Verified Execution Traces

### Scenario A: Admin Approves Appointment (`yes`)
```text
Patient: I am Ramesh. Please book an appointment with Dr. Rajesh Kumar for tomorrow at 3 PM

[CLINIC ADMIN APPROVAL REQUIRED]
Patient: Ramesh
Doctor:  Dr. Rajesh Kumar (Cardiology)
Date:    2026-12-01
Time:    15:00
Fee:     Rs. 1200

Approve appointment? (yes / no): yes

MediCare Bot: Appointment Confirmed! Booking ID: MC-4821. Patient: Ramesh, Doctor: Dr. Rajesh Kumar (Cardiology), Date: 2026-12-01, Time: 15:00, Consultation Fee: Rs. 1200.
```
*Result: 1 row appended to `data/appointments.csv`.*

---

### Scenario B: Admin Declines Appointment (`no`)
```text
Patient: My name is Sneha. I want to book a checkup with Dr. Priya Sharma for Friday at 10 AM

[CLINIC ADMIN APPROVAL REQUIRED]
Patient: Sneha
Doctor:  Dr. Priya Sharma (General Medicine)
Date:    2026-12-05
Time:    10:00
Fee:     Rs. 500

Approve appointment? (yes / no): no

MediCare Bot: Notice for Sneha: Your requested appointment could not be confirmed by clinic administration at this time. A clinic care coordinator will call you to reschedule.
```
*Result: No data written to `data/appointments.csv`.*
