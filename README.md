# Amharic PDF Translator

AI-assisted English-to-Amharic PDF translation with a React web interface and a Python processing API.

> **Development status:** initial foundation. This repository is not yet a validated 427-page translation product. PDF reconstruction, OCR, persistent job storage, and production deployment must pass the staged tests described below before the full manual is processed.

## Architecture

- **Frontend:** React + Vite, deployed to Vercel.
- **API:** FastAPI + PyMuPDF, deployed to Render.
- **Translation:** Google Gemini through the official `google-genai` SDK.
- **Database / job state:** PostgreSQL (planned integration before production).
- **Long-running processing:** dedicated Render background worker and durable object storage (required before large-document production runs).
- **OCR:** Tesseract (optional system dependency; OCR workflow is a later milestone).

## Repository layout

```text
.
├── backend/
│   ├── app/
│   │   ├── api/routes.py
│   │   ├── core/config.py
│   │   ├── services/pdf_service.py
│   │   ├── services/translator.py
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── .env.example
├── .gitignore
├── render.yaml
└── vercel.json
```

## Local development

### Requirements
- Python 3.12
- Node.js 20 or newer
- A Gemini API key from Google AI Studio

### 1. Backend (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and add your Gemini API key. Then run:

```powershell
uvicorn app.main:app --app-dir backend --reload
```

API: http://127.0.0.1:8000  
Swagger docs: http://127.0.0.1:8000/docs

### 2. Frontend

Open a second PowerShell terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open the Vite URL printed in the terminal (normally http://localhost:5173).

## Environment variables

See [`.env.example`](.env.example). Never commit `.env`, `.env.local`, API keys, uploaded manuals, generated PDFs, or user data.

## Deployment

### Render
Create a **Python Web Service** from this repository:
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set `GEMINI_API_KEY` and `FRONTEND_ORIGIN` in Render environment variables.

The included `render.yaml` is a starting blueprint. A web service alone is not sufficient for reliable 427-page processing: add a background worker, durable file/object storage, and persistent job state before production use. Render's local filesystem must not be treated as durable storage.

### Vercel
Import this repository into Vercel and set the project Root Directory to `frontend`. Set `VITE_API_BASE_URL` to the deployed Render API URL. The included `vercel.json` configures SPA routing.

## Translation and PDF limitations

- Gemini translates extracted text; it does not guarantee clinical correctness. A qualified reviewer must check healthcare content.
- Text extraction does not detect every text element embedded in photographs or scanned pages. OCR is required for those pages.
- Replacing text while retaining exact layout is difficult, especially for tables, multi-column pages, and diagrams. Do not assume visual fidelity until the generated PDF is inspected page by page.
- The first milestone is a small-page test, not the full 427-page manual.
- Keep the original PDF unchanged and maintain a separate output file.

## Tests

```powershell
pytest backend/tests -q
```

## Roadmap

1. API and frontend foundation.
2. PDF inspection and extraction tests.
3. Gemini translation, glossary, retry and caching.
4. Amharic font shaping and layout reconstruction.
5. OCR and image-text workflow.
6. Durable jobs, checkpoints and storage.
7. Deployment hardening and end-to-end tests.
8. Small sample validation, then full-document processing.

## License
No license has been selected yet. All rights reserved by default.
