from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Booking(db.Model):
    __tablename__ = 'bookings'

    id           = db.Column(db.Integer, primary_key=True)
    patient_id   = db.Column(db.String(20), unique=True)
    cancel_token = db.Column(db.String(100), unique=True)
    first_name   = db.Column(db.String(100))
    last_name    = db.Column(db.String(100))
    phone        = db.Column(db.String(20))
    email        = db.Column(db.String(100))
    branch       = db.Column(db.String(100))
    service      = db.Column(db.String(100))
    date         = db.Column(db.String(20))
    time         = db.Column(db.String(20))
    status       = db.Column(db.String(20), default='pending')
    created_at   = db.Column(db.DateTime, default=datetime.now)


class Message(db.Model):
    __tablename__ = 'messages'

    id          = db.Column(db.Integer, primary_key=True)
    first_name  = db.Column(db.String(100))
    last_name   = db.Column(db.String(100))
    phone       = db.Column(db.String(20))
    email       = db.Column(db.String(100))
    message     = db.Column(db.Text)
    status      = db.Column(db.String(20), default='new')
    admin_note  = db.Column(db.Text)
    received_at = db.Column(db.String(20))


class Payment(db.Model):
    __tablename__ = 'payments'

    id             = db.Column(db.Integer, primary_key=True)
    patient_name   = db.Column(db.String(200))
    service        = db.Column(db.String(100))
    amount         = db.Column(db.Float, default=0)
    total_amount   = db.Column(db.Float, default=0)
    balance        = db.Column(db.Float, default=0)
    method         = db.Column(db.String(50), default='Cash')
    date           = db.Column(db.String(20))
    reference      = db.Column(db.String(100))
    notes          = db.Column(db.Text)
    payment_status = db.Column(db.String(20), default='paid')


class Feedback(db.Model):
    __tablename__ = 'feedback'

    id                  = db.Column(db.Integer, primary_key=True)
    cancel_token        = db.Column(db.String(100))
    patient_name        = db.Column(db.String(200))
    phone               = db.Column(db.String(20))
    branch              = db.Column(db.String(100))
    service             = db.Column(db.String(100))
    appointment_date    = db.Column(db.String(20))
    appointment_time    = db.Column(db.String(20))
    overall_rating      = db.Column(db.Integer)
    staff_rating        = db.Column(db.Integer)
    cleanliness_rating  = db.Column(db.Integer)
    waiting_rating      = db.Column(db.Integer)
    treatment_rating    = db.Column(db.Integer)
    recommend           = db.Column(db.String(10))
    comment             = db.Column(db.Text)
    submitted_at        = db.Column(db.String(30))