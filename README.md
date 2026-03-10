# Face Recognition Attendance System

A web-based attendance system that uses face recognition to automatically mark attendance. Built with Python (Flask), OpenCV, and the `face_recognition` library.

## Features

- **User registration** – Register students/employees with name, ID, department/class, email, phone
- **Face dataset** – Capture multiple face images per user via webcam; images stored and labeled by user ID
- **Face recognition** – Real-time detection; compares detected face with stored encodings and marks attendance
- **Attendance** – Automatic marking with date/time, one record per person per day (no duplicates)
- **Database** – SQLite store for persons and attendance; admin can view, edit, delete
- **Reports** – Daily, monthly, and individual reports; export to **PDF**, **Excel**, **CSV**
- **Admin dashboard** – Add/remove users, view attendance, generate reports, train face model
- **Live recognition** – Continuous webcam scan; displays recognized name and ID
- **Login** – Admin-only access; default credentials: `admin` / `admin123` (change in production)
- **Email notifications** – When a person has an email in their profile: **Present** email is sent automatically when attendance is marked via Live Recognition; **Absent** emails can be sent from the Attendance page to everyone with no attendance for a chosen date.

## Requirements

- **Hardware:** Webcam
- **Software:** Python 3.8+

## Installation

1. **Clone or copy** the project folder.

2. **Create a virtual environment (recommended):**
   ```bash
   cd "Face Recognition"
   python -m venv venv
   venv\Scripts\activate    # Windows
   # source venv/bin/activate   # Linux/Mac
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   Note: `face_recognition` and `dlib` may require a C++ build toolchain on Windows. If installation fails, consider using a pre-built wheel or conda.

4. **Optional:** Copy `.env.example` to `.env` and set `SECRET_KEY`, `DATABASE_URL`, and email (see **Email notifications** below).

## Run the application

```bash
python app.py
```

- Open **http://127.0.0.1:5000** in a browser.
- Log in with **admin** / **admin123**.
- **Register a person** (Dashboard → Register Person or Persons → Add Person).
- **Capture face** – After adding a person, capture the required number of face images (default 5) and click **Train model**.
- **Live recognition** – Go to Live Recognition; the system will detect faces and mark attendance automatically (once per day per person).
- **Reports** – Use the Reports section for daily/monthly/individual reports and export (PDF/Excel/CSV).

## Project structure

```
Face Recognition/
├── app.py              # Flask app, routes, report export
├── config.py           # Configuration (paths, DB, tolerance)
├── models.py           # Admin, Person, Attendance models
├── face_service.py     # Face capture, encoding, recognition
├── requirements.txt
├── templates/          # HTML templates
├── face_dataset/       # Stored face images (per user_id)
├── face_encodings/     # Stored encodings (.pkl per user)
└── attendance.db       # SQLite DB (created on first run)
```

## Email notifications (optional)

To send **Present** / **Absent** emails, set in `.env` (or environment):

- `MAIL_SERVER` (e.g. `smtp.gmail.com`)
- `MAIL_PORT` (e.g. `587`)
- `MAIL_USE_TLS=true`
- `MAIL_USERNAME` – your email
- `MAIL_PASSWORD` – app password (for Gmail, use an App Password)
- `MAIL_DEFAULT_SENDER` – sender address

Ensure each **person** has an **Email** set when registering. When attendance is marked (Live Recognition), a **Present** email is sent to that person. From **Attendance**, use **Send absent emails** to notify everyone with no attendance for the selected date.

## Configuration (`config.py`)

- `CAPTURE_IMAGES_COUNT` – Number of face images to capture per user (default 5).
- `FACE_MATCH_TOLERANCE` – Recognition strictness (default 0.5; lower = stricter).
- `SECRET_KEY` – Set via environment variable in production.
- `DATABASE_URL` – Default SQLite; can switch to MySQL/PostgreSQL.

## Security notes

- Change the default admin password after first login.
- Set a strong `SECRET_KEY` in production (e.g. in `.env`).
- Use HTTPS in production.
- For kiosk mode, the recognition API can be called without login; restrict network access or add auth if needed.

## Push to Git (safe)

These files are **not** pushed (in `.gitignore`), so it is safe to push:

- `.env` (passwords, keys, email credentials)
- `venv/`
- `attendance.db`, `face_dataset/`, `face_encodings/`, `reports/`

**Commands (run from project folder):**

```bash
cd "Face Recognition"
git init
git add .
git status   # confirm .env and venv are not listed
git commit -m "Face Recognition Attendance System"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git branch -M main
git push -u origin main
```

Use **.env.example** on the server to create a new `.env` with real values; never commit `.env`.

## Deploy on a server

1. **Clone** the repo on the server (no `.env` or data will be there).
2. **Create `.env`** on the server (copy from `.env.example`) and set:
   - `SECRET_KEY` – long random string
   - `DATABASE_URL` – e.g. SQLite path or MySQL URL
   - `MAIL_*` – if you use email
3. **Run with a production server:**
   ```bash
   pip install -r requirements.txt
   set PRODUCTION=1
   python app.py
   ```
   Or use **Waitress** (already in requirements) or **Gunicorn** (Linux) with `PRODUCTION=1`.
4. **HTTPS:** Put the app behind Nginx/Apache or a reverse proxy with SSL.
5. **Change** the default admin password after first login on the server.

## Optional enhancements (not included)

- Mask detection  
- Mobile app  
- Cloud storage  
- Email/SMS notifications  
- LMS integration  

## License

Use and modify as needed for your project.
