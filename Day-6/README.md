# OPC_Day-6: LangGraph Agent & Workflow for MediCare Health Clinic

This project implements a stateful, tool-calling conversational agent and workflow using **LangGraph** and **Groq** (`openai/gpt-oss-120b`) for **MediCare Health Clinic**. The agent autonomously evaluates patient inquiries, determines when clinic tools are needed, executes tool calls in a cyclic ReAct graph, and returns verified responses grounded strictly in clinic data.

---

## 1. Architecture & Graph Design

The agent is built on a cyclic LangGraph topology:

```
          ┌─────────────┐
          │    START    │
          └──────┬──────┘
                 │
                 ▼
          ┌─────────────┐
   ┌─────►│   chatbot   │◄────┐
   │      └──────┬──────┘     │
   │             │            │
   │   (calls tools?)         │
   │      ┌──────┴──────┐     │
   │  Yes │             │ No  │
   │      ▼             ▼     │
   │ ┌─────────┐   ┌───────┐  │
   │ │  tools  │   │  END  │  │
   │ └────┬────┘   └───────┘  │
   │      │                   │
   └──────┴───────────────────┘
```

### Key Components:

1. **State Definition (`State`)**:
   - Built on `TypedDict` using `Annotated[list, add_messages]` from `langgraph.graph.message` to maintain an append-only conversation history across LLM reasoning steps and tool outputs.

2. **MediCare Clinic Tools**:
   - `check_doctor_schedule`: Returns doctor OPD availability, shifts, and departments.
   - `get_service_fee`: Looks up consultation charges, ECG reviews, and health packages.
   - `book_appointment`: Generates confirmed booking IDs (`MC-XXXX`) and records appointment details.
   - `get_clinic_policy`: Enforces 4-hour cancellation rules, casualty/emergency protocols, and cashless insurance partners.
   - `wikipedia`: Handles external medical queries and reference lookups.

3. **Dynamic Model Discovery**:
   - Automatically probes the Groq endpoint via `groq.models.list()` to select the active production model (`openai/gpt-oss-120b`), preventing 404 model errors.

4. **Graph Execution & Visualization**:
   - Built using `StateGraph`, `ToolNode(tools=clinic_tools)`, and `tools_condition`.
   - Renders a Mermaid diagram of the graph architecture in Colab (`draw_mermaid_png`).
   - Streams every intermediate thought, tool call, and observation using `graph.stream(..., stream_mode="values")`.

---

## 2. Google Colab Setup & Execution

1. **Secrets Setup**:
   - Add `GROQ_API_KEY` in Colab's Secrets tab (Key icon) and turn on **Notebook access**.
2. **Execution**:
   - Run the script in a single Colab cell. It installs dependencies, binds tools to the LLM, builds the graph, and executes the test suite.

---

## 3. Verified Execution Traces (from Live Run)

### Test 1: Multi-Tool Schedule & Fee Inquiry
- **User**: *"What are Dr. Priya Sharma's consultation hours and fee?"*
- **Tool Calls**:
  1. `check_doctor_schedule(doctor_name="Dr. Priya Sharma")` ➔ Available Mon–Sat, 9:00 AM – 1:00 PM.
  2. `get_service_fee(service_name="Consultation with Dr. Priya Sharma")` ➔ Standard consultation starts from Rs. 500.
- **Agent Output**: Synthesizes hours (Mon–Sat, 9:00 AM – 1:00 PM) and fees (starting at Rs. 500) accurately.

### Test 2: Clinic Policy Evaluation
- **User**: *"Can I cancel my appointment 2 hours before the visit and get a full refund?"*
- **Tool Call**: `get_clinic_policy(topic="cancellation")` ➔ 100% refund at least 4 hours before; 50% fee within 4 hours.
- **Agent Output**: Explains clearly that cancelling 2 hours before incurs a 50% fee and is ineligible for a full refund.

### Test 3: Automated Appointment Booking
- **User**: *"Book an appointment for Ramesh with Dr. Rajesh Kumar for tomorrow at 3 PM"*
- **Tool Call**: `book_appointment(patient_name="Ramesh", doctor_name="Dr. Rajesh Kumar", appointment_date="2026-11-29", appointment_time="15:00")`
- **Agent Output**: Confirms appointment with Booking ID `MC-7238` for Ramesh with Dr. Rajesh Kumar at 3:00 PM on 29 Nov 2026.
