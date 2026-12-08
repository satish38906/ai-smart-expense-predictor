# Deployment Guide: Neon + Render + Vercel

Deploy in this order, because each step needs a value from the previous one.

## 1. Database - Neon PostgreSQL

1. Create a free project at <https://neon.tech>.
2. Copy the **connection string** from the dashboard (it looks like
   `postgresql://user:password@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require`). Keep `sslmode=require`.
3. Create the tables from your computer (needs Python + the backend requirements installed):
   ```bash
   export DATABASE_URL="<your neon connection string>"
   export JWT_SECRET_KEY="temporary-value-only-needed-by-the-config-check"
   python backend/init_db.py
   ```
   Or paste the contents of `database/schema.sql` into Neon's **SQL Editor** and run it.
   The script is idempotent, so re-running it is safe.

## 2. Backend - Render

1. Push the whole repository to GitHub.
2. In Render choose **New -> Blueprint** and select the repository. Render reads `render.yaml`.
   (Manual alternative: New -> Web Service, root directory = repository root,
   build command `pip install -r backend/requirements.txt`,
   start command `gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`,
   health check path `/api/health`.)
3. Set the environment variables when prompted:
   - `DATABASE_URL` = the Neon connection string
   - `CORS_ORIGINS` = your Vercel URL (you can set a placeholder now and update it in step 3), e.g. `https://my-expense-app.vercel.app`
   - `JWT_SECRET_KEY` is generated automatically by the blueprint
4. After the deploy finishes open `https://<your-service>.onrender.com/api/health`. It should return `{"status":"ok"}`.

Note: on Render's free plan the service sleeps after inactivity, so the first request after a pause can take 30-60 seconds.

## 3. Frontend - Vercel

1. In Vercel choose **Add New -> Project** and import the same repository.
2. Set **Root Directory** to `frontend`. Vercel detects Vite automatically
   (build command `npm run build`, output directory `dist`). `vercel.json` already rewrites all routes to `index.html` so page refreshes work.
3. Add the environment variable `VITE_API_URL` = `https://<your-service>.onrender.com` (no trailing slash).
4. Deploy, then copy the Vercel URL.

## 4. Connect them

Go back to Render -> your service -> Environment and set `CORS_ORIGINS` to the exact Vercel
URL (no trailing slash; several origins can be comma-separated). Render restarts the service.
Open the Vercel URL, register an account and test.

## Troubleshooting

| Symptom | Cause / fix |
|---------|-------------|
| Browser console shows a CORS error | `CORS_ORIGINS` does not exactly match the frontend URL (scheme + host, no trailing slash) |
| "Cannot reach the server" in the app | Wrong `VITE_API_URL`, or the Render service is still waking up. Rebuild the frontend after changing the variable |
| Backend crashes at start with "Missing required environment variables" | Set `DATABASE_URL` and `JWT_SECRET_KEY` in Render |
| Database connection fails with a hostname/DNS error | Copy the hostname from the Neon connection details again and verify the machine's DNS/network; a password change will not fix name resolution |
| `relation "users" does not exist` | Step 1.3 was not run against the Neon database |
| `/api/health` reports an incomplete schema | Run `python backend/init_db.py` with the correct Neon `DATABASE_URL`; the schema script is idempotent and preserves existing rows |
| `SSL connection required` | The connection string lost `?sslmode=require` |
| Blank page on refresh at a sub-route | `frontend/vercel.json` was not deployed (root directory must be `frontend`) |

## Security checklist before submitting

- `.env` files are in `.gitignore`; only `.env.example` files are committed
- Rotate the Neon password if it was ever pasted into chat or committed
- Use a strong random `JWT_SECRET_KEY` (Render generates one)
