"""Face Recognition Attendance System - Main Flask application."""
import os
from datetime import datetime, date, time
from pathlib import Path
from io import BytesIO

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, request, jsonify, render_template, redirect, url_for, flash, send_file
from flask_cors import CORS
from flask_login import LoginManager, login_required, login_user, logout_user, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.utils import secure_filename

import base64
from config import Config, WORK_DIR
from models import db, Admin, Person, Attendance

# Optional: OpenCV/face recognition (skip on Vercel to avoid FUNCTION_INVOCATION_FAILED)
face_svc = None
cv2 = None
np = None
if os.environ.get("VERCEL") != "1":
    try:
        import cv2 as _cv2
        import numpy as _np
        from face_service import FaceService
        try:
            Config().FACE_DATASET_DIR.mkdir(parents=True, exist_ok=True)
            Config().FACE_ENCODINGS_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        face_svc = FaceService(
            Config.FACE_DATASET_DIR,
            Config.FACE_ENCODINGS_DIR,
            tolerance=Config.FACE_MATCH_TOLERANCE,
        )
        cv2 = _cv2
        np = _np
    except Exception:
        pass

app = Flask(__name__)
app.config.from_object(Config())
csrf = CSRFProtect(app)
CORS(app)
db.init_app(app)

# Ensure tables and default admin exist (required on Vercel where __main__ is not run)
with app.app_context():
    try:
        WORK_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    db.create_all()
    if not Admin.query.first():
        admin = Admin(username="admin")
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()

# Email (optional)
try:
    from flask_mail import Mail, Message
    mail = Mail(app)
except ImportError:
    mail = None
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access this page."


@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))


def send_attendance_email(person, present, att_date=None, time_in=None):
    """Send present/absent email to person. Returns True if sent, False otherwise."""
    if not person or not (person.email and person.email.strip()):
        return False
    if not mail or not app.config.get("MAIL_SERVER"):
        return False
    try:
        if present:
            subject = "Attendance: Marked PRESENT"
            body = f"Hello {person.name},\n\nYou have been marked PRESENT for {att_date} at {time_in}.\n\nThis is an automated message from the Face Recognition Attendance System."
        else:
            subject = "Attendance: Marked ABSENT"
            body = f"Hello {person.name},\n\nYou have been marked ABSENT for {att_date} (no attendance recorded).\n\nThis is an automated message from the Face Recognition Attendance System."
        msg = Message(
            subject=subject,
            recipients=[person.email.strip()],
            body=body,
        )
        mail.send(msg)
        return True
    except Exception as e:
        if app.debug:
            flash(f"Email failed: {e}", "error")
        return False


# ---------- Auth ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        data = (request.get_json(silent=True) or {}) if request.is_json else request.form
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""
        admin = Admin.query.filter_by(username=username).first()
        if admin and admin.check_password(password):
            login_user(admin)
            if request.is_json:
                return jsonify({"success": True, "redirect": url_for("dashboard")})
            return redirect(url_for("dashboard"))
        if request.is_json:
            return jsonify({"success": False, "message": "Invalid username or password"}), 401
        flash("Invalid username or password", "error")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ---------- Dashboard ----------
@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    total_persons = Person.query.count()
    today = date.today()
    today_count = Attendance.query.filter(Attendance.date == today).count()
    return render_template(
        "dashboard.html",
        total_persons=total_persons,
        today_count=today_count,
    )


# ---------- Admin users (add more so you can login with any username/password) ----------
@app.route("/admins")
@login_required
def admins_list():
    admins = Admin.query.order_by(Admin.username).all()
    return render_template("admins_list.html", admins=admins)


@app.route("/admins/add", methods=["GET", "POST"])
@login_required
def admin_add():
    if request.method == "POST":
        data = (request.get_json(silent=True) or {}) if request.is_json else request.form
        username = (data.get("username") or "").strip()
        password = (data.get("password") or "").strip()
        if not username or not password:
            flash("Username and password are required.", "error")
            return redirect(url_for("admin_add"))
        if Admin.query.filter_by(username=username).first():
            flash("That username already exists.", "error")
            return redirect(url_for("admin_add"))
        admin = Admin(username=username)
        admin.set_password(password)
        admin.email = (data.get("email") or "").strip() or None
        db.session.add(admin)
        db.session.commit()
        flash(f"Admin '{username}' created. You can now login with that username and password.", "success")
        return redirect(url_for("admins_list"))
    return render_template("admin_add.html")


@app.route("/admins/<int:admin_id>/delete", methods=["POST"])
@login_required
def admin_delete(admin_id):
    admin = Admin.query.get_or_404(admin_id)
    if admin.id == current_user.id:
        flash("You cannot delete your own account.", "error")
        return redirect(url_for("admins_list"))
    db.session.delete(admin)
    db.session.commit()
    flash("Admin removed.", "success")
    return redirect(url_for("admins_list"))


# ---------- Persons (CRUD) ----------
@app.route("/persons")
@login_required
def persons_list():
    persons = Person.query.order_by(Person.user_id).all()
    return render_template("persons.html", persons=persons)


@app.route("/persons/add", methods=["GET", "POST"])
@login_required
def person_add():
    if request.method == "POST":
        data = (request.get_json(silent=True) or {}) if request.is_json else request.form
        user_id = (data.get("user_id") or "").strip()
        name = (data.get("name") or "").strip()
        if not user_id or not name:
            if request.is_json:
                return jsonify({"success": False, "message": "user_id and name required"}), 400
            flash("User ID and Name are required", "error")
            return redirect(url_for("person_add"))
        if Person.query.filter_by(user_id=user_id).first():
            if request.is_json:
                return jsonify({"success": False, "message": "User ID already exists"}), 400
            flash("User ID already exists", "error")
            return redirect(url_for("person_add"))
        person = Person(
            user_id=user_id,
            name=name,
            department=(data.get("department") or "").strip() or None,
            email=(data.get("email") or "").strip() or None,
            phone=(data.get("phone") or "").strip() or None,
        )
        db.session.add(person)
        db.session.commit()
        if request.is_json:
            return jsonify({"success": True, "person_id": person.id, "user_id": person.user_id})
        flash("Person added. Now capture face images.", "success")
        return redirect(url_for("person_capture", person_id=person.id))
    return render_template("person_add.html")


@app.route("/persons/<int:person_id>/edit", methods=["GET", "POST"])
@login_required
def person_edit(person_id):
    person = Person.query.get_or_404(person_id)
    if request.method == "POST":
        data = (request.get_json(silent=True) or {}) if request.is_json else request.form
        name = (data.get("name") or "").strip()
        if not name:
            flash("Name is required.", "error")
            return redirect(url_for("person_edit", person_id=person.id))
        person.name = name
        person.department = (data.get("department") or "").strip() or None
        person.email = (data.get("email") or "").strip() or None
        person.phone = (data.get("phone") or "").strip() or None
        db.session.commit()
        flash("Person updated.", "success")
        return redirect(url_for("persons_list"))
    return render_template("person_edit.html", person=person)


@app.route("/persons/<int:person_id>/capture", methods=["GET", "POST"])
@csrf.exempt
@login_required
def person_capture(person_id):
    person = Person.query.get_or_404(person_id)
    if request.method == "POST":
        if not face_svc:
            return jsonify({"success": False, "message": "Face recognition not available on this server (e.g. Vercel). Deploy on Railway or a VPS for camera features."}), 503
        frame = None
        idx = 0
        # Prefer file upload (multipart/form-data) – more reliable than JSON base64
        if request.files and request.files.get("image"):
            f = request.files["image"]
            idx = int(request.form.get("index", 0))
            buf = np.frombuffer(f.read(), dtype=np.uint8)
            frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        else:
            data = request.get_json(silent=True) or {}
            if not data or "image" not in data:
                return jsonify({"success": False, "message": "No image"}), 400
            try:
                img_b64 = data["image"]
                if "," in img_b64:
                    img_b64 = img_b64.split(",", 1)[-1]
                img_data = base64.b64decode(img_b64)
                nparr = np.frombuffer(img_data, dtype=np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                idx = int(data.get("index", 0))
            except Exception as e:
                return jsonify({"success": False, "message": str(e)}), 400
        if frame is None:
            return jsonify({"success": False, "message": "Invalid image"}), 400
        face_svc.save_image(person.user_id, idx, frame)
        user_dir = face_svc.dataset_dir / person.user_id
        count = len(list(user_dir.glob("*.jpg"))) if user_dir.exists() else (idx + 1)
        return jsonify({"success": True, "saved": idx, "count": count})
    return render_template("person_capture.html", person=person, capture_count=Config.CAPTURE_IMAGES_COUNT)


@app.route("/persons/<int:person_id>/train", methods=["POST"])
@csrf.exempt
@login_required
def person_train(person_id):
    person = Person.query.get_or_404(person_id)
    if not face_svc:
        return jsonify({"success": False, "message": "Face recognition not available on this server."}), 503
    count = face_svc.build_encodings_from_dataset(person.user_id)
    person.face_images_count = count
    person.encodings_path = str(face_svc._model_path)
    db.session.commit()
    return jsonify({"success": True, "encodings_count": count})


@app.route("/persons/<int:person_id>/delete", methods=["POST"])
@login_required
def person_delete(person_id):
    person = Person.query.get_or_404(person_id)
    user_id = person.user_id
    if face_svc:
        import shutil
        d = face_svc.dataset_dir / user_id
        if d.exists():
            shutil.rmtree(d)
        face_svc.retrain_all()
    db.session.delete(person)
    db.session.commit()
    if request.is_json:
        return jsonify({"success": True})
    flash("Person removed.", "success")
    return redirect(url_for("persons_list"))


# ---------- Attendance (mark & list) ----------
@app.route("/api/attendance/recognize", methods=["POST"])
@csrf.exempt
def api_recognize():
    """Accept a frame image, return recognized user_id and mark attendance if not duplicate."""
    if not face_svc:
        return jsonify({"success": True, "recognized": False, "message": "Face recognition not available on this server."})
    data = request.get_json(silent=True) or {}
    if not data or "image" not in data:
        return jsonify({"success": False, "message": "No image"}), 400
    try:
        img_b64 = data["image"]
        if "," in img_b64:
            img_b64 = img_b64.split(",", 1)[-1]
        img_data = base64.b64decode(img_b64)
        nparr = np.frombuffer(img_data, dtype=np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            return jsonify({"success": False, "message": "Invalid image"}), 400
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 400
    user_id, confidence = face_svc.recognize_face(frame)
    if not user_id:
        return jsonify({"success": True, "recognized": False, "user_id": None})
    person = Person.query.filter_by(user_id=user_id).first()
    if not person:
        return jsonify({"success": True, "recognized": False, "user_id": user_id})
    today = date.today()
    existing = Attendance.query.filter_by(person_id=person.id, date=today).first()
    if existing:
        return jsonify({
            "success": True,
            "recognized": True,
            "user_id": user_id,
            "name": person.name,
            "attendance_marked": False,
            "message": "Already marked today",
        })
    att = Attendance(person_id=person.id, date=today, time_in=datetime.now().time())
    db.session.add(att)
    db.session.commit()
    send_attendance_email(person, present=True, att_date=today, time_in=att.time_in.strftime("%H:%M:%S"))
    return jsonify({
        "success": True,
        "recognized": True,
        "user_id": user_id,
        "name": person.name,
        "attendance_marked": True,
        "time": att.time_in.strftime("%H:%M:%S"),
    })


@app.route("/attendance")
@login_required
def attendance_list():
    page = request.args.get("page", 1, type=int)
    date_filter = request.args.get("date")
    user_id_filter = request.args.get("user_id", "").strip()
    q = Attendance.query.join(Person).order_by(Attendance.date.desc(), Attendance.time_in.desc())
    if date_filter:
        try:
            d = datetime.strptime(date_filter, "%Y-%m-%d").date()
            q = q.filter(Attendance.date == d)
        except ValueError:
            pass
    if user_id_filter:
        q = q.filter(Person.user_id == user_id_filter)
    pagination = q.paginate(page=page, per_page=20)
    mail_configured = bool(mail and app.config.get("MAIL_SERVER"))
    return render_template("attendance.html", pagination=pagination, date_filter=date_filter, user_id_filter=user_id_filter, mail_configured=mail_configured)


@app.route("/attendance/<int:att_id>/delete", methods=["POST"])
@login_required
def attendance_delete(att_id):
    att = Attendance.query.get_or_404(att_id)
    db.session.delete(att)
    db.session.commit()
    if request.is_json:
        return jsonify({"success": True})
    flash("Record deleted.", "success")
    return redirect(url_for("attendance_list"))


@app.route("/send-absent-emails", methods=["POST"])
@login_required
def send_absent_emails():
    """Send 'Absent' email to all persons with email who have no attendance for today (or given date)."""
    if not mail or not app.config.get("MAIL_SERVER"):
        flash("Email is not configured. Add MAIL_SERVER, MAIL_USERNAME, MAIL_PASSWORD in .env to send notifications.", "error")
        return redirect(url_for("attendance_list"))
    date_str = request.form.get("date") or request.args.get("date")
    today = date.today()
    if date_str:
        try:
            today = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            pass
    present_ids = {a.person_id for a in Attendance.query.filter_by(date=today).all()}
    all_with_email = Person.query.filter(Person.email.isnot(None), Person.email != "").all()
    absent_persons = [p for p in all_with_email if p.id not in present_ids]
    if not absent_persons:
        flash(f"No one to notify for {today} (everyone with an email is already marked present, or no persons have email).", "info")
        return redirect(url_for("attendance_list"))
    sent = 0
    for p in absent_persons:
        if send_attendance_email(p, present=False, att_date=today):
            sent += 1
    flash(f"Sent absent notification to {sent} of {len(absent_persons)} person(s) for {today}.", "success")
    return redirect(url_for("attendance_list"))


# ---------- Reports ----------
@app.route("/reports")
@login_required
def reports():
    return render_template("reports.html")


@app.route("/reports/daily")
@login_required
def report_daily():
    d = request.args.get("date")
    if not d:
        d = date.today().isoformat()
    try:
        day = datetime.strptime(d, "%Y-%m-%d").date()
    except ValueError:
        day = date.today()
    records = Attendance.query.filter(Attendance.date == day).join(Person).order_by(Person.user_id).all()
    fmt = request.args.get("format", "html")
    if fmt == "csv":
        return _export_csv([("Date", "User ID", "Name", "Department", "Time In")] + [
            (r.date.isoformat(), r.person.user_id, r.person.name, r.person.department or "", r.time_in.strftime("%H:%M:%S"))
            for r in records
        ], f"daily_attendance_{day}.csv")
    if fmt == "xlsx":
        return _export_excel_daily(day, records, f"daily_attendance_{day}.xlsx")
    if fmt == "pdf":
        return _export_pdf_daily(day, records, f"daily_attendance_{day}.pdf")
    return render_template("report_daily.html", day=day, records=records)


@app.route("/reports/monthly")
@login_required
def report_monthly():
    year = request.args.get("year", type=int) or date.today().year
    month = request.args.get("month", type=int) or date.today().month
    from sqlalchemy import func
    from datetime import date as date_type
    start = date_type(year, month, 1)
    if month == 12:
        end = date_type(year + 1, 1, 1)
    else:
        end = date_type(year, month + 1, 1)
    records = db.session.query(
        Attendance.date,
        func.count(Attendance.id).label("count"),
    ).filter(
        Attendance.date >= start,
        Attendance.date < end,
    ).group_by(Attendance.date).order_by(Attendance.date).all()
    fmt = request.args.get("format", "html")
    if fmt == "csv":
        rows = [("Date", "Present Count")] + [(r.date.isoformat(), r.count) for r in records]
        return _export_csv(rows, f"monthly_attendance_{year}_{month:02d}.csv")
    if fmt == "xlsx":
        return _export_excel_monthly(year, month, records, f"monthly_attendance_{year}_{month:02d}.xlsx")
    if fmt == "pdf":
        return _export_pdf_monthly(year, month, records, f"monthly_attendance_{year}_{month:02d}.pdf")
    return render_template("report_monthly.html", year=year, month=month, records=records)


@app.route("/reports/individual")
@login_required
def report_individual():
    user_id = request.args.get("user_id", "").strip()
    person = Person.query.filter_by(user_id=user_id).first() if user_id else None
    records = []
    if person:
        records = Attendance.query.filter_by(person_id=person.id).order_by(Attendance.date.desc()).limit(100).all()
    fmt = request.args.get("format", "html")
    if person and fmt == "csv":
        rows = [("Date", "User ID", "Name", "Time In")] + [
            (r.date.isoformat(), person.user_id, person.name, r.time_in.strftime("%H:%M:%S")) for r in records
        ]
        return _export_csv(rows, f"individual_{person.user_id}.csv")
    if person and fmt == "xlsx":
        return _export_excel_individual(person, records, f"individual_{person.user_id}.xlsx")
    if person and fmt == "pdf":
        return _export_pdf_individual(person, records, f"individual_{person.user_id}.pdf")
    persons = Person.query.order_by(Person.user_id).all()
    return render_template("report_individual.html", person=person, records=records, persons=persons)


def _export_csv(rows, filename):
    import csv
    buf = BytesIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow(row)
    buf.seek(0)
    return send_file(buf, mimetype="text/csv", as_attachment=True, download_name=filename)


def _export_excel_daily(day, records, filename):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Daily"
    ws.append(["Date", "User ID", "Name", "Department", "Time In"])
    for r in records:
        ws.append([r.date.isoformat(), r.person.user_id, r.person.name, r.person.department or "", r.time_in.strftime("%H:%M:%S")])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=filename)


def _export_excel_monthly(year, month, records, filename):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Monthly"
    ws.append(["Date", "Present Count"])
    for r in records:
        ws.append([r.date.isoformat(), r.count])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=filename)


def _export_excel_individual(person, records, filename):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Individual"
    ws.append(["Date", "User ID", "Name", "Time In"])
    for r in records:
        ws.append([r.date.isoformat(), person.user_id, person.name, r.time_in.strftime("%H:%M:%S")])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=filename)


def _export_pdf_daily(day, records, filename):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"Daily Attendance - {day}", styles["Title"]), Spacer(1, 12)]
    data = [["Date", "User ID", "Name", "Department", "Time In"]]
    for r in records:
        data.append([r.date.isoformat(), r.person.user_id, r.person.name, r.person.department or "", r.time_in.strftime("%H:%M:%S")])
    t = Table(data)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.grey), ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
        ("BACKGROUND", (0, 1), (-1, -1), colors.beige), ("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=filename)


def _export_pdf_monthly(year, month, records, filename):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"Monthly Attendance - {year}-{month:02d}", styles["Title"]), Spacer(1, 12)]
    data = [["Date", "Present Count"]]
    for r in records:
        data.append([r.date.isoformat(), str(r.count)])
    t = Table(data)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.grey), ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=filename)


def _export_pdf_individual(person, records, filename):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"Individual Attendance - {person.name} ({person.user_id})", styles["Title"]), Spacer(1, 12)]
    data = [["Date", "Time In"]]
    for r in records:
        data.append([r.date.isoformat(), r.time_in.strftime("%H:%M:%S")])
    t = Table(data)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.grey), ("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=filename)


# ---------- Live recognition page ----------
@app.route("/live")
@login_required
def live():
    return render_template("live.html")


# ---------- Init DB & default admin ----------
def init_db():
    with app.app_context():
        db.create_all()
        if not Admin.query.first():
            admin = Admin(username="admin")
            admin.set_password("admin123")
            db.session.add(admin)
            db.session.commit()
            print("Default admin created: username=admin, password=admin123")


if __name__ == "__main__":
    import os
    init_db()
    if os.environ.get("PRODUCTION"):
        from waitress import serve
        print("Starting production server at http://127.0.0.1:5000")
        serve(app, host="0.0.0.0", port=5000)
    else:
        app.run(debug=True, host="0.0.0.0", port=5000)
