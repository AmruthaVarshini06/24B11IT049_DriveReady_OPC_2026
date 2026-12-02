# OPC_Day-8: Multi-Agent AI Workforce with a Supervisor for MediCare Health Clinic

This project implements a complete **multi-agent AI workforce** coordinated by a **Supervisor** in LangGraph for **MediCare Health Clinic**. It brings together three specialized roles—**Reception & Patient Support**, **Marketing (Health Campaigns)**, and **Operations & Billing**—with a mandatory **Human-in-the-Loop Admin Approval** checkpoint, persistent **ChromaDB** clinic FAQs, loop protection (`recursion_limit`), and structured audit logging (`team.log`).

---

## 1. Team Roles & Shared-State Contract

### Role Cards
1. **Reception & Patient Support (`reception`)**
   - **Job**: Answer patient questions on doctor schedules, consultation fees, and clinic policies; collect complete appointment details (`patient_name`, `doctor_name`, `date`, `time`).
   - **Tools**: `check_doctor_schedule`, `get_service_fee`, `search_clinic_faq`.
   - **Reads**: `message` | **Writes**: `reply`, `appointment`, `done`.
   - **Never**: Confirm or save appointments without admin approval.

2. **Marketing & Outreach (`marketing`)**
   - **Job**: Draft short, trustworthy health awareness and clinic announcement posts when requested by the owner (`Owner: ...`).
   - **Tools**: None (drafting only).
   - **Reads**: `message` | **Writes**: `post`, `reply`, `done`.
   - **Never**: Invent discounts, fees, or unverified medical claims.

3. **Operations & Billing (`operations`)**
   - **Job**: Save approved appointments to `data/appointments.csv`, assign a Booking ID (`MC-XXXX`), and issue a consultation receipt.
   - **Tools**: `save_appointment`.
   - **Reads**: `appointment` | **Writes**: `receipt`, `reply`, `done`.
   - **Never**: Run without passing through `admin_approval`.

---

## 2. Supervisor Graph & Control Flow

```
                       ┌─────────────┐
                       │    START    │
                       └──────┬──────┘
                              │
                              ▼
                       ┌─────────────┐
            ┌─────────►│ supervisor  │◄──────────┐
            │          └──────┬──────┘           │
            │                 │                  │
            │     ┌───────────┼───────────┐      │
            │     ▼           ▼           ▼      │
            │ ┌─────────┐ ┌─────────┐ ┌───────┐  │
            │ │marketing│ │reception│ │admin_ │  │
            │ └────┬────┘ └────┬────┘ │approv.│  │
            │      │           │      └───┬───┘  │
            │      │           │     yes / \ no  │
            │      │           │        ▼   ▼    │
            │      │           │  ┌─────┐ ┌────┐ │
            │      │           │  │ ops │ │dec.│ │
            │      │           │  └──┬──┘ └─┬──┘ │
            │      │           │     │      │    │
            └──────┴───────────┴─────┴──────┴────┘
                              │
                       (FINISH / END)
```

### Key Safeguards
- **Hybrid Supervisor Decision**: Uses instant, zero-token Python code rules for deterministic completion states (`"approved" in state`, `"marketing" in done`, `"reception" in done and not state.get("appointment")`), and calls the LLM structured `Decision` only when routing judgement is required.
- **Recursion Limit**: Configured with `"recursion_limit": 15` and `GraphRecursionError` handling to prevent runaway agent loops.
- **Audit Logging**: Every supervisor routing choice, tool call, approval decision, and receipt is written to `team.log` via Python `logging`.

---

## 3. Project Structure (VS Code)

```
my-ai-workforce/
├── app.py              # Terminal runner, interrupt handler, and logging setup
├── team.py             # TeamState contract, supervisor, and LangGraph wiring
├── agents.py           # reception, marketing, admin_approval, operations, decline
├── tools.py            # Groq LLM, ChromaDB FAQ store, clinic tools, CSV storage
├── requirements.txt    # Dependencies
├── .env                # GROQ_API_KEY (never committed)
├── .gitignore          # Excludes .env, .venv/, data/*.csv, data/chroma/, team.log
├── data/
│   ├── appointments.csv
│   └── chroma/
└── team.log            # Execution trace log
```

---

## 4. How to Run

### In VS Code
1. Install dependencies in your `.venv`:
   ```bash
   pip install -r requirements.txt
   ```
2. Ensure `.env` contains `GROQ_API_KEY=...`.
3. Run the workforce:
   ```bash
   python app.py
   ```

### In Google Colab
Paste the contents of `OPC_Day-8.py` into a single Colab cell and run it with `GROQ_API_KEY` enabled in Colab Secrets.

---

## 5. Multi-Agent Sign-Off Test Cases

1. **Patient Policy Question**: `"What is your cancellation policy?"` ➔ `supervisor` ➔ `reception` (`search_clinic_faq`) ➔ `supervisor` ➔ `FINISH`. No approval needed.
2. **Approved Appointment**: `"I am Ramesh. Please book an appointment with Dr. Rajesh Kumar for tomorrow at 3 PM"` ➔ `reception` ➔ `admin_approval` (`yes`) ➔ `operations` ➔ saves to `data/appointments.csv` and issues receipt.
3. **Declined Appointment**: Same flow with `no` at `admin_approval` ➔ `decline` ➔ polite reschedule message; nothing saved.
4. **Owner Announcement**: `"Owner: write a heart health awareness post for World Heart Day with Dr. Rajesh Kumar"` ➔ `supervisor` ➔ `marketing` ➔ draft post returned for review.
5. **Audit Trail**: Inspect `team.log` to verify every routing reason and action timestamp.
