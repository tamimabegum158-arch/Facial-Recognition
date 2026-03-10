"""Database models for Face Recognition Attendance System."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Admin(UserMixin, db.Model):
    """Admin user for login and system management."""
    __tablename__ = "admins"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Person(db.Model):
    """Registered student/employee with face data."""
    __tablename__ = "persons"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(50), unique=True, nullable=False)  # ID number
    name = db.Column(db.String(120), nullable=False)
    department = db.Column(db.String(120))  # Department or Class
    email = db.Column(db.String(120))
    phone = db.Column(db.String(30))
    face_images_count = db.Column(db.Integer, default=0)
    encodings_path = db.Column(db.String(256))  # Path to stored encodings file
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    attendances = db.relationship("Attendance", backref="person", lazy="dynamic", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Person {self.user_id} - {self.name}>"


class Attendance(db.Model):
    """Single attendance record (one per person per day)."""
    __tablename__ = "attendances"
    id = db.Column(db.Integer, primary_key=True)
    person_id = db.Column(db.Integer, db.ForeignKey("persons.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time_in = db.Column(db.Time, nullable=False)
    time_out = db.Column(db.Time)  # Optional: for future check-out
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("person_id", "date", name="unique_person_date"),)

    def __repr__(self):
        return f"<Attendance {self.person_id} on {self.date}>"
