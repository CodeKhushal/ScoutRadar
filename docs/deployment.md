# ScoutRadar — Deployment Guide (Free Tier + Docker)

> **Honest Free-Tier Note:** Strictly free, no-credit-card platforms have real limits (such as cold starts / spin-down after inactivity and compute hour quotas). This guide configures ScoutRadar to run **at $0/month with zero credit card** for demos, interviews, and early users — **not** guaranteed 99.99% enterprise SLA.

---

## 1. Recommended $0 Stack (No Credit Card Required)

| Component | Service | Plan | Notes |
|---|---|---|---|
| **Frontend (React SPA)** | **Vercel** | Hobby (Free) | Global CDN, automatic HTTPS, SPA rewrites via `frontend/vercel.json` |
| **Backend API + Worker** | **Render** | Free Web Service | Uses `backend/Dockerfile` + `EMBEDDED_WORKER=true` so API and monitoring worker run in one free container |
| **PostgreSQL Database** | **Neon** | Free Tier | Serverless Postgres (`sslmode` auto-normalized to `ssl=require` for `asyncpg`) |
| **Email OTP (Free)** | **Gmail App Password** or **Brevo Free SMTP** | Free | Works out of the box via `EMAIL_PROVIDER=smtp` |
| **AI Investigation (Free)** | **Google Gemini API** | Free Tier | `gemini-2.5-flash` free quota (or fallback to `mock` offline mode) |
| **OAuth (Free)** | **Google Cloud + GitHub OAuth** | Free | Register production callback URLs |
| **CI/CD (Free)** | **GitHub Actions** | Free (public repo) | `.github/workflows/ci.yml` |
| **Keep-Alive Ping (Optional)** | **cron-job.org** or **UptimeRobot** | Free | Pings `/health` every 10–14 min so Render Free stays warm (check provider TOS and monthly free hours!) |

---

## 2. Important Reality Check on "Always On" Free Hosting

- **Render Free Web Service** spins down after ~15 minutes without inbound HTTP requests. It also provides **750 free instance-hours/month** (enough for 1 service running 24/7 in a 31-day month = 744 hours).
- If the web service sleeps, `EMBEDDED_WORKER` also pauses until the next HTTP request wakes it up (~30–60s cold start).
- **To keep demos responsive** during interviews/social launches: use a free monitor (e.g., cron-job.org) to hit `https://<your-render-app>.onrender.com/health` every ~10 minutes.
- **Neon Free** pauses compute after inactivity and wakes automatically in ~1–2 seconds on the next query.
- **When you outgrow free limits:** switch `EMBEDDED_WORKER=false` and run `python -m app.worker.main` as a dedicated worker container.

---

## 3. Step-by-Step Free Deployment

### Step 1: Push Repository to GitHub
```bash
git add .
git commit -m "ScoutRadar full-stack MVP with multi-LLM AI, OAuth, OTP & Phase 8 readiness"
git push origin main
```

### Step 2: Create Free PostgreSQL on Neon
1. Sign up at https://neon.tech (no card required).
2. Create project `scoutradar` (pick a region close to your Render region).
3. Copy the **Connection String** (looks like `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require`).
4. Paste it directly as `DATABASE_URL` — ScoutRadar automatically converts `postgresql://` → `postgresql+asyncpg://`, renames `sslmode` → `ssl`, and drops `channel_binding` so `asyncpg` connects cleanly.

### Step 3: Deploy Backend + Embedded Worker on Render (Free)
1. Sign up at https://render.com with GitHub (no card required for Free Web Service).
2. Click **New + → Blueprint** (uses `render.yaml`) **or** **New + → Web Service** pointing to your repo:
   - **Root Directory:** `backend`
   - **Runtime:** `Docker`
   - **Instance Type:** `Free`
   - **Health Check Path:** `/health`
3. Set these **Environment Variables** in Render:

| Variable | Example / Value | Required? |
|---|---|---|
| `APP_ENV` | `production` | Yes |
| `DEBUG` | `false` | Yes |
| `LOG_LEVEL` | `INFO` | Yes |
| `RUN_MIGRATIONS` | `true` | Yes (auto-runs `alembic upgrade head` on boot) |
| `EMBEDDED_WORKER` | `true` | Yes (runs monitoring worker inside free web container) |
| `ALLOW_PRIVATE_NETWORK_TARGETS` | `false` | Yes (enforced in production) |
| `JWT_SECRET_KEY` | Random 48+ char string (Render `generateValue`) | Yes |
| `DATABASE_URL` | Your Neon connection string | Yes |
| `FRONTEND_URL` | `https://your-app.vercel.app` | Yes (after Step 4) |
| `CORS_ORIGINS` | `https://your-app.vercel.app` | Yes (comma-separated, no trailing slash) |
| `OAUTH_REDIRECT_BASE_URL` | `https://scoutradar-api.onrender.com` | If using OAuth |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | From Google Cloud Console | Optional |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | From GitHub OAuth Apps | Optional |
| `EMAIL_PROVIDER` | `smtp` (or `console` if skipping real email) | Yes |
| `EMAIL_FROM` | `your-email@gmail.com` | If `smtp` |
| `SMTP_HOST` / `SMTP_PORT` | `smtp.gmail.com` / `587` | If `smtp` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | Gmail address / 16-char App Password | If `smtp` |
| `AI_DEFAULT_PROVIDER` | `gemini` (or `mock` without key) | Yes |
| `GEMINI_API_KEY` | From Google AI Studio (free tier) | Optional |
| `AI_EMBEDDING_PROVIDER` | `local` (free, zero API calls) or `gemini` | Recommended: `local` |

4. Deploy and copy your live backend URL (e.g., `https://scoutradar-api.onrender.com`).
5. Verify:
   - `https://scoutradar-api.onrender.com/health` → `{"status":"ok",...}`
   - `https://scoutradar-api.onrender.com/health/ready` → `{"status":"ready","database":"ok"}`

### Step 4: Deploy Frontend on Vercel (Free)
1. Sign up at https://vercel.com with GitHub (no card required).
2. **Add New Project** → import your repo.
3. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add **Environment Variable**:
   - `VITE_API_BASE_URL` = `https://scoutradar-api.onrender.com/api/v1` *(exact backend URL + `/api/v1`)*
5. Click **Deploy** and copy your Vercel URL (e.g., `https://scoutradar.vercel.app`).
6. Go back to **Render** and set:
   - `FRONTEND_URL` = `https://scoutradar.vercel.app`
   - `CORS_ORIGINS` = `https://scoutradar.vercel.app`
   - *(Redeploy Render if it doesn't auto-redeploy.)*

### Step 5: Configure Google & GitHub OAuth Production Callback URLs
- **Google Cloud Console → OAuth 2.0 Client → Authorized redirect URIs:**
  - `https://scoutradar-api.onrender.com/api/v1/auth/oauth/google/callback`
- **GitHub → Settings → Developer settings → OAuth Apps → Authorization callback URL:**
  - `https://scoutradar-api.onrender.com/api/v1/auth/oauth/github/callback`

### Step 6: Local Full-Stack Docker Compose (Optional)
```bash
cp .env.example .env
# Edit .env with a real JWT_SECRET_KEY (32+ chars)
docker compose up --build
```
Services:
- Frontend: `http://localhost:5173`
- API + Docs: `http://localhost:8000/docs`
- Worker: separate `scoutradar-worker` container (`EMBEDDED_WORKER=false`)
- Postgres: `localhost:5432`
