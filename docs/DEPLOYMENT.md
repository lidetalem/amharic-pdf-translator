# Deploy: Neon + Render + Vercel

Secrets go into Render, never into GitHub files. GitHub "Actions secrets" are only for workflows; this app does not need them.

1. **Gemini**: create a key at https://aistudio.google.com/apikey.
2. **Neon** (neon.tech): create a project and copy the connection string (`postgresql://...`). Tables are created automatically.
3. **Render** (render.com): New > Blueprint > this repository. Enter:
   - `DATABASE_URL`: the Neon string
   - `GEMINI_API_KEY`: your key
   - `APP_PASSWORD`: a long password you make up
   - `FRONTEND_ORIGIN`: `http://localhost:5173` for now
4. Open `https://YOUR-SERVICE.onrender.com/health`; it should show `"status":"ok"`.
5. **Vercel** (vercel.com): Add New > Project > this repository. Set Root Directory to `frontend` and add `VITE_API_BASE_URL` = your Render URL. Deploy.
6. In Render set `FRONTEND_ORIGIN` to the Vercel URL (`https://...vercel.app`) and let it redeploy.
7. Open the Vercel URL, enter the app password, upload a PDF and translate pages 1-3.

## How it works
The browser (Vercel) sends the PDF to the API (Render). Render sends only page text to Gemini, writes the Amharic into the PDF, and stores files and finished translations in Neon.

## Free-tier limits
Render's free service sleeps when idle, so the first request can take about a minute. Keep the tab open during a job. Its memory and Neon's storage are small: a very large PDF may fail, so split it into parts. Files are deleted on the first upload after they are a day old.
