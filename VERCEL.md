# Deploy Face Recognition Attendance on Vercel

Vercel can run your Flask app as serverless functions. Follow the steps below, and be aware of the **limitations** at the end.

---

## Steps to deploy

### 1. Push your code to GitHub

Your repo is already at:  
**https://github.com/tamimabegum158-arch/Facial-Recognition**

### 2. Sign in to Vercel

- Go to [vercel.com](https://vercel.com) and sign in (use **GitHub**).
- Click **Add New…** → **Project**.

### 3. Import the repo

- Select **tamimabegum158-arch/Facial-Recognition**.
- Vercel will detect **Flask** from `app.py`.
- **Root Directory:** leave as is (or set to the folder that contains `app.py` if you use a monorepo).
- **Build Command:** leave default or set to:  
  `pip install -r requirements.txt`
- **Output Directory:** leave empty for Flask.

### 4. Set environment variables

In the project → **Settings** → **Environment Variables**, add:

| Name           | Value                    | Notes                    |
|----------------|--------------------------|--------------------------|
| `SECRET_KEY`   | (long random string)     | Required; e.g. 32+ chars |
| `DATABASE_URL` | (optional, see below)    | Use for persistent DB   |

- **SECRET_KEY:** Generate one, e.g. run locally:  
  `python -c "import secrets; print(secrets.token_hex(32))"`
- **DATABASE_URL:** For persistent data, use a hosted database (e.g. [Vercel Postgres](https://vercel.com/docs/storage/vercel-postgres), [Neon](https://neon.tech), or any PostgreSQL/MySQL URL). If you leave it empty, the app may use SQLite in a temporary directory (data not persistent; see limitations).

### 5. Deploy

- Click **Deploy**.
- The app **skips loading OpenCV on Vercel** (`VERCEL=1`), so the serverless function should start without the previous 500 / `FUNCTION_INVOCATION_FAILED` error. Login, dashboard, persons list, attendance list, and reports work; face capture and live recognition show a “not available on this server” message.
- If the **build** fails (e.g. `opencv-contrib-python` too large), in **Settings → General → Build & Development Settings** set **Install Command** to:  
  `pip install -r requirements-vercel.txt`
- Wait for the build. If it still fails, check the build logs (see limitations below).

### 6. Open your app

- After a successful deploy, Vercel gives you a URL like:  
  `https://facial-recognition-xxx.vercel.app`
- Open it and log in (default **admin** / **admin123**), then change the password.

---

## Important limitations on Vercel

| Limitation            | Why it matters |
|-----------------------|----------------|
| **No persistent disk** | SQLite and local files (e.g. `face_dataset/`, `face_encodings/`) are **not** persistent. Data can be lost on redeploy or after some time. Use **DATABASE_URL** with a hosted DB for persons/attendance. |
| **No webcam on server** | Live face recognition and “capture face” need a camera. On Vercel you only have the **web app**. Users must use a **local or other server** with a camera for capture and live recognition, or you host the camera part elsewhere. |
| **Large dependencies**  | `opencv-contrib-python` and `numpy` are big. Build can be slow or hit size limits. If the deploy fails, try removing heavy libs for a “dashboard-only” deploy or use a platform that allows larger runtimes (e.g. Railway, Render). |
| **Request timeout**     | Hobby plan has a ~30s timeout. Heavy face recognition or report generation might time out. |
| **Serverless**         | Each request can run in a new instance. In-memory state is not shared; anything that must persist must be in a database or external storage. |

---

## Recommendation

- **Full app (face capture + live recognition + DB):** Use **Railway**, **Render**, or a **VPS** (see [DEPLOY.md](DEPLOY.md)). There you can use SQLite or a real DB, store face data on disk, and run the camera part.
- **Vercel:** Use it for the **web UI and API** (login, dashboard, reports, attendance list) with an **external database**, and run **face capture / live recognition** on a machine or server that has a camera and talks to the same API/DB if you need that feature.

---

## Optional: use Vercel Postgres as database

1. In the Vercel project, go to **Storage** → create **Postgres**.
2. In **Environment Variables**, use the `POSTGRES_URL` (or similar) as `DATABASE_URL`.
3. Your app uses SQLAlchemy; switch `DATABASE_URL` to a Postgres URL (e.g. `postgresql://...`) and install `psycopg2-binary` in `requirements.txt` so the same app code works with Postgres on Vercel.

After that, at least **persons and attendance** can be stored in Postgres; face images and recognition still need a different solution (e.g. external storage + a server with camera).
