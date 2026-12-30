# Deployment guide

## Before deployment
The initial implementation supports API health checks, PDF structural inspection, and a sample text translation endpoint. It does **not** yet implement a complete background PDF translation/export workflow.

## Render API
1. Push the repository to GitHub.
2. In Render, create a new Blueprint and select this repository, or create a Python Web Service manually.
3. Use `backend` as Root Directory.
4. Build: `pip install -r requirements.txt`
5. Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
6. Set `GEMINI_API_KEY` as a secret environment variable.
7. Set `FRONTEND_ORIGIN` to the deployed Vercel URL.
8. Verify `https://YOUR-RENDER-SERVICE.onrender.com/health`.

## Vercel frontend
1. Import the same repository.
2. Set Root Directory to `frontend`.
3. Set `VITE_API_BASE_URL` to the Render service URL (no trailing slash).
4. Deploy and test PDF inspection.

## Production requirements before 427 pages
- Move uploaded PDFs and outputs to durable object storage (S3-compatible storage or equivalent).
- Add PostgreSQL-backed document/job records.
- Add a separate background worker and durable queue; do not run a 427-page job inside a web request.
- Add resumable page-level checkpoints, retries, deduplication and cancellation.
- Add authentication, per-user quotas, upload scanning, retention/deletion controls and rate limiting.
- Add OCR and font assets, and test Amharic shaping on representative pages.
- Validate the output PDF visually and programmatically before declaring a job complete.

Never expose the Gemini key in frontend environment variables. Only server-side variables may contain secrets.
