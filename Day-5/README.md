# OPC_Day-5: Document RAG System for MediCare Health Clinic

This project implements an end-to-end Retrieval-Augmented Generation (RAG) system for **MediCare Health Clinic**. It enables patients and front-desk staff to ask natural-language questions about clinic doctors, consultation charges, OPD timings, cancellation rules, and emergency guidelines, retrieving accurate, verified answers directly from clinic documentation without hallucination.

---

## 1. System Architecture & Components

The implementation follows a five-stage retrieval and generation pipeline:

```
[Clinic PDF Document]
         │
         ▼
[PyMuPDF / OCR Extraction]  ──► Extracts full textual content
         │
         ▼
[Sliding Window Chunking]   ──► Splits into 400-char chunks (80-char overlap)
         │
         ▼
[SentenceTransformer]       ──► Encodes chunks into 384-d normalized vectors (all-MiniLM-L6-v2)
         │
         ▼
[FAISS Vector Index]        ──► Fast IndexFlatIP cosine similarity search
         │
         ▼
[Top-3 Relevant Chunks]     ──► Injected as grounded context into prompt
         │
         ▼
[Groq LLM (llama-3.1-8b)]   ──► Generates factual, context-bounded answers
```

### Detailed Pipeline Breakdown:

1. **Document Ingestion & Text Extraction**:
   - Uses `PyMuPDF` (`pymupdf`) for high-speed direct text extraction from PDF files.
   - Includes OCR fallback via `pytesseract` and `Pillow` for image-based or scanned document pages.
   - Automatically initializes and embeds the comprehensive clinic manual (`medicare_clinic_guide.pdf`).

2. **Chunking Strategy**:
   - Employs a sliding window algorithm with a chunk size of 400 characters and an overlap of 80 characters.
   - Overlap ensures that medical policies, doctor schedules, and pricing details spanning boundary lines are never truncated.

3. **Semantic Dense Embeddings**:
   - Uses the `all-MiniLM-L6-v2` transformer model from Hugging Face.
   - Produces 384-dimensional dense vectors normalized to unit length so that inner product (`IndexFlatIP`) equals cosine similarity.

4. **Vector Search with FAISS**:
   - Stores all document vectors inside an in-memory `faiss.IndexFlatIP` index.
   - Query vectors are compared against all chunks to retrieve the top-3 most relevant passages in sub-milliseconds.

5. **Grounded Generation via Groq**:
   - Runs `llama-3.1-8b-instant` hosted on Groq for ultra-low latency response generation.
   - Utilizes strict system prompt boundaries requiring the assistant to reply solely using retrieved clinic documentation.
   - Explicitly rejects speculative answers for queries outside the clinic's published documentation.

---

## 2. MediCare Clinic Knowledge Base

The underlying document indexes the following clinic services and policies:

- **Doctors & Schedules**:
  - **Dr. Priya Sharma** (Senior General Physician): Mon–Sat, 9:00 AM – 1:00 PM (Fee: Rs. 500).
  - **Dr. Rajesh Kumar** (Consultant Cardiologist): Tue, Thu, Sat, 2:00 PM – 6:00 PM (Fee: Rs. 1,200).
  - **Dr. Ananya Iyer** (Senior Pediatrician): Mon–Fri, 10:00 AM – 4:00 PM (Fee: Rs. 800).
- **Packages & Diagnostics**:
  - General Consultation: Rs. 500.
  - Comprehensive Health Checkup Package: Rs. 1,500.
  - Senior Citizen Wellness Package: Rs. 2,200.
  - Pediatric Immunization: MRP + Rs. 300 administration fee.
- **Clinic Policies**:
  - **Cancellation & Refunds**: 100% refund if cancelled at least 4 hours before the appointment; 50% fee if cancelled within 4 hours.
  - **Emergency Protocol**: Chest pain, acute breathlessness, or severe trauma must report immediately to the 24/7 Emergency Casualty or call 108/112 (outpatient booking is prohibited for emergencies).
  - **Payment & Insurance**: Cashless hospitalization available for Star Health, HDFC ERGO, ICICI Lombard, and Care Health Insurance with prior authorization.

---

## 3. How to Run in Google Colab

1. **Open a new notebook** in Google Colab and name it `OPC_Day-5`.
2. **Add Groq API Key**:
   - Click the **Key icon** (Secrets) on the left sidebar.
   - Click **+ Add new secret**.
   - Name: `GROQ_API_KEY`
   - Value: Your Groq API key (`gsk_...`).
   - Enable the toggle **"Notebook access"**.
3. **Run Code**:
   - Paste the single-cell code and click **Run**.
   - The cell installs all required dependencies (`pymupdf`, `sentence-transformers`, `faiss-cpu`, `groq`), compiles the document index, and runs the verification test cases automatically.

---

## 4. Test Queries & Grounded Results

| Test Query | Retrieved Context & Verified Output |
|:---|:---|
| **What are Dr. Priya Sharma's consultation hours and fees?** | Available Monday to Saturday from 9:00 AM to 1:00 PM. Consultation fee is Rs. 500. |
| **Can I cancel my appointment 2 hours before the visit and get a full refund?** | No. Full refund is only available if cancelled at least 4 hours prior. Cancellations under 4 hours incur a 50% fee. |
| **What should I do if a patient has sudden severe chest pain and breathlessness?** | Report immediately to the 24/7 Casualty / Emergency Trauma unit or call 108/112. Regular appointment booking cannot be used for emergency symptoms. |
| **Do you offer cardiology services on Fridays?** | No. Dr. Rajesh Kumar (Cardiologist) is available only on Tuesday, Thursday, and Saturday. |
