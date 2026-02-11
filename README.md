# GuardianRAG – Caregiver Intelligence (MVP)

Local prototype only. No vector database; logs stored as JSON files. You supply your own **OpenAI API key** in the Streamlit UI.

## Setup

```powershell
cd PATH\TO\THE\PROJECT
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

**Terminal 1 – Backend**

```powershell
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 – Frontend**

```powershell
streamlit run streamlit_app.py
```

In the Streamlit **sidebar**, set your **OpenAI API key**. It is sent only to the backend and used for the auditor (chat model). It is not stored on disk.

## Features (MVP)

- **Add log**: Left panel – date + caregiver note, stored locally per patient.
- **Ask**: Right panel – question is answered by the auditor using local logs and your OpenAI key; risk level and evidence are shown.

Data is stored under `data/logs/<patient_id>.json`.
