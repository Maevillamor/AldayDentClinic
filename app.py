from flask import Flask, render_template, request, jsonify, redirect, session
import json, os, urllib.request, urllib.parse, uuid, random
from datetime import datetime

from models import *

app = Flask(__name__)


app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:PIT-25.2006@localhost:3306/Alday_Dental'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'alday-dental-admin-secret-2024'

ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'alday2024'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOOKINGS_FILE  = os.path.join(BASE_DIR, 'bookings.json')
MESSAGES_FILE  = os.path.join(BASE_DIR, 'messages.json')
PAYMENTS_FILE  = os.path.join(BASE_DIR, 'payments.json')
FEEDBACK_FILE  = os.path.join(BASE_DIR, 'feedback.json')

SEMAPHORE_API_KEY  = 'YOUR_SEMAPHORE_API_KEY_HERE'
SEMAPHORE_SENDER   = 'AldayDental'
SEMAPHORE_API_URL  = 'https://api.semaphore.co/api/v4/messages'
CLINIC_WEBSITE     = 'https://yourwebsite.com'

SERVICES = [
    {'name': 'Teeth Cleaning',      'price': 'Starting ₱500'},
    {'name': 'Teeth Whitening',     'price': 'Starting ₱2,500'},
    {'name': 'Orthodontics',        'price': 'Starting ₱25,000'},
    {'name': 'Dental Crowns',       'price': 'Starting ₱5,000'},
    {'name': 'Tooth Extraction',    'price': 'Starting ₱500'},
    {'name': 'Dental Implants',     'price': 'Starting ₱35,000'},
    {'name': 'Veneers',             'price': 'Starting ₱8,000'},
    {'name': 'Root Canal',          'price': 'Starting ₱5,000'},
    {'name': 'Pediatric Dentistry', 'price': 'Starting ₱300'},
    {'name': 'Consultation',        'price': 'Free'},
]

def generate_patient_id(existing_ids=None):
    existing_ids = existing_ids or set()
    while True:
        pid = 'ADC-' + str(random.randint(10000, 99999))
        if pid not in existing_ids:
            return pid

def send_sms(phone, message):
    if not SEMAPHORE_API_KEY or SEMAPHORE_API_KEY == 'YOUR_SEMAPHORE_API_KEY_HERE':
        print(f'[SMS SKIPPED] No API key set. Message for {phone}: {message}')
        return False
    try:
        number = phone.strip()
        if number.startswith('09'):
            number = '63' + number[1:]
        elif number.startswith('+63'):
            number = number[1:]
        payload = urllib.parse.urlencode({
            'apikey':      SEMAPHORE_API_KEY,
            'number':      number,
            'message':     message,
            'sendername':  SEMAPHORE_SENDER,
        }).encode('utf-8')
        req  = urllib.request.Request(SEMAPHORE_API_URL, data=payload, method='POST')
        resp = urllib.request.urlopen(req, timeout=10)
        result = json.loads(resp.read().decode())
        print(f'[SMS SENT] {phone} → status: {result}')
        return True
    except Exception as e:
        print(f'[SMS ERROR] {e}')
        return False


def sms_booking_received(booking):
    pid_line = f"Your Patient ID: {booking.get('patient_id', '')}. " if booking.get('patient_id') else ''
    msg = (
        f"Hi {booking['first_name']}! We received your appointment request at "
        f"Alday Dental Clinic ({booking.get('branch','')}) on "
        f"{booking.get('date','')} at {booking.get('time','')} for "
        f"{booking.get('service','')}. {pid_line}"
        f"We will confirm your appointment shortly. "
        f"To check your status or cancel, visit: {CLINIC_WEBSITE}/status"
    )
    send_sms(booking['phone'], msg)


def sms_booking_confirmed(booking):
    cancel_token = booking.get('cancel_token', '')
    cancel_url   = f"{CLINIC_WEBSITE}/cancel/{cancel_token}" if cancel_token else f"{CLINIC_WEBSITE}/status"
    msg = (
        f"Hi {booking['first_name']}! Your appointment at Alday Dental Clinic "
        f"({booking.get('branch','')}) is CONFIRMED for "
        f"{booking.get('date','')} at {booking.get('time','')}. "
        f"Service: {booking.get('service','')}. "
        f"Need to cancel? Visit: {cancel_url}"
    )
    send_sms(booking['phone'], msg)


def sms_booking_cancelled(booking):
    msg = (
        f"Hi {booking['first_name']}, your appointment at Alday Dental Clinic "
        f"on {booking.get('date','')} at {booking.get('time','')} has been "
        f"CANCELLED. To rebook, visit: {CLINIC_WEBSITE}/book or call us at 0916-787-0278."
    )
    send_sms(booking['phone'], msg)


def sms_booking_done(booking):
    msg = (
        f"Hi {booking['first_name']}! Thank you for visiting Alday Dental Clinic. "
        f"We hope your visit went well. Book your next appointment at: {CLINIC_WEBSITE}/book"
    )
    send_sms(booking['phone'], msg)

def load_json(filepath):
    try:
        if os.path.exists(filepath):
            with open(filepath, 'r') as f:
                return json.load(f)
    except Exception:
        pass
    return []


def save_json(filepath, data):
    try:
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        print(f'Saved {len(data)} records to {filepath}')
    except Exception as e:
        print(f'Save error: {e}')


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect('/admin/login')
        return f(*args, **kwargs)
    return decorated


def migrate_patient_ids():
    bookings = load_json(BOOKINGS_FILE)
    existing_ids = {b['patient_id'] for b in bookings if b.get('patient_id')}
    changed = False
    for booking in bookings:
        if not booking.get('patient_id'):
            pid = generate_patient_id(existing_ids)
            booking['patient_id'] = pid
            existing_ids.add(pid)
            changed = True
            print(f"[MIGRATE] Assigned {pid} to {booking.get('first_name','')} {booking.get('last_name','')}")
    if changed:
        save_json(BOOKINGS_FILE, bookings)
        print(f'[MIGRATE] Patient ID migration complete.')
    else:
        print(f'[MIGRATE] All bookings already have Patient IDs.')

migrate_patient_ids()

# ── Public Routes ──────────────────────────────────────────────────────────

@app.route('/')
def home():
    feedback_list = load_json(FEEDBACK_FILE)
    featured = [f for f in feedback_list if f.get('overall_rating', 0) >= 4]
    return render_template('index.html', featured_reviews=featured)


@app.route('/branches')
def branches():
    return render_template('branches.html')


@app.route('/services')
def services():
    return render_template('services.html')


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        try:
            data = request.get_json()
            if data:
                messages = load_json(MESSAGES_FILE)
                data['status'] = 'new'
                data['received_at'] = datetime.now().strftime('%Y-%m-%d')
                messages.append(data)
                save_json(MESSAGES_FILE, messages)
            return jsonify({'status': 'success'})
        except Exception as e:
            print(f'Contact error: {e}')
            return jsonify({'status': 'error'}), 500
    return render_template('contact.html')


@app.route('/book', methods=['GET', 'POST'])
def book():
    if request.method == 'POST':
        try:
            data = request.get_json()
            if data:
                bookings = load_json(BOOKINGS_FILE)
                existing_ids = {b['patient_id'] for b in bookings if b.get('patient_id')}
                data['status']       = 'pending'
                data['cancel_token'] = str(uuid.uuid4())
                data['patient_id']   = generate_patient_id(existing_ids)
                if 'services' in data and 'service' not in data:
                    data['service'] = data.pop('services')
                bookings.append(data)
                save_json(BOOKINGS_FILE, bookings)
                sms_booking_received(data)
            return jsonify({
                'status':     'success',
                'message':    'Booking received!',
                'patient_id': data.get('patient_id', '')
            })
        except Exception as e:
            print(f'Booking error: {e}')
            return jsonify({'status': 'error'}), 500
    return render_template('book.html')


@app.route('/status')
def status():
    return render_template('status.html')


# ── Cancel Routes ──────────────────────────────────────────────────────────

@app.route('/cancel/<token>')
def cancel_via_link(token):
    bookings = load_json(BOOKINGS_FILE)
    booking  = next((b for b in bookings if b.get('cancel_token') == token), None)
    if not booking:
        return render_template('cancel_result.html',
                               success=False,
                               message="We couldn't find that appointment. It may have already been cancelled.")
    if booking.get('status') in ('cancelled', 'done'):
        return render_template('cancel_result.html',
                               success=False,
                               message=f"This appointment is already marked as '{booking['status']}'.")
    return render_template('cancel_confirm.html', booking=booking, token=token)


@app.route('/cancel/<token>/confirm', methods=['POST'])
def cancel_confirm(token):
    bookings   = load_json(BOOKINGS_FILE)
    real_index = next((i for i, b in enumerate(bookings) if b.get('cancel_token') == token), None)
    if real_index is None:
        return render_template('cancel_result.html', success=False, message="Appointment not found.")
    booking = bookings[real_index]
    if booking.get('status') in ('cancelled', 'done'):
        return render_template('cancel_result.html',
                               success=False,
                               message=f"This appointment is already '{booking['status']}'.")
    bookings[real_index]['status'] = 'cancelled'
    save_json(BOOKINGS_FILE, bookings)
    sms_booking_cancelled(bookings[real_index])
    return render_template('cancel_result.html',
                           success=True,
                           message=f"Your appointment on {booking.get('date','')} at {booking.get('time','')} has been cancelled.")


@app.route('/api/cancel-appointment', methods=['POST'])
def api_cancel_appointment():
    try:
        data  = request.get_json()
        name  = f"{data.get('first_name','')} {data.get('last_name','')}".strip().lower()
        phone = data.get('phone', '').strip()
        token = data.get('cancel_token', '')
        bookings = load_json(BOOKINGS_FILE)
        idx = next(
            (i for i, b in enumerate(bookings)
             if b.get('cancel_token') == token
             and f"{b.get('first_name','')} {b.get('last_name','')}".strip().lower() == name
             and b.get('phone', '').strip() == phone),
            None
        )
        if idx is None:
            return jsonify({'status': 'error', 'message': 'Appointment not found or details do not match.'}), 404
        booking = bookings[idx]
        if booking.get('status') in ('cancelled', 'done'):
            return jsonify({'status': 'error', 'message': f"Appointment is already '{booking['status']}'."}), 400
        bookings[idx]['status'] = 'cancelled'
        save_json(BOOKINGS_FILE, bookings)
        sms_booking_cancelled(bookings[idx])
        return jsonify({'status': 'success', 'message': 'Appointment cancelled successfully.'})
    except Exception as e:
        print(f'Cancel error: {e}')
        return jsonify({'status': 'error', 'message': 'An error occurred.'}), 500


# ── Feedback Route ─────────────────────────────────────────────────────────

@app.route('/api/submit-feedback', methods=['POST'])
def submit_feedback():
    try:
        data           = request.get_json()
        token          = data.get('cancel_token', '').strip()
        overall_rating = data.get('overall_rating')
        category       = data.get('category_ratings', {})
        recommend      = data.get('recommend')
        comment        = data.get('comment', '').strip()

        if not token:
            return jsonify({'status': 'error', 'message': 'Missing appointment reference.'}), 400
        if not overall_rating or not (1 <= int(overall_rating) <= 5):
            return jsonify({'status': 'error', 'message': 'Please provide a valid rating (1–5).'}), 400

        bookings = load_json(BOOKINGS_FILE)
        booking  = next((b for b in bookings if b.get('cancel_token') == token), None)

        if not booking:
            return jsonify({'status': 'error', 'message': 'Appointment not found.'}), 404
        if booking.get('status') != 'done':
            return jsonify({'status': 'error', 'message': 'Feedback can only be submitted for completed appointments.'}), 403

        feedback_list = load_json(FEEDBACK_FILE)
        already_rated = any(f.get('cancel_token') == token for f in feedback_list)
        if already_rated:
            return jsonify({'status': 'error', 'message': 'Feedback has already been submitted for this appointment.'}), 409

        feedback_entry = {
            'cancel_token':        token,
            'patient_name':        f"{booking.get('first_name','')} {booking.get('last_name','')}".strip(),
            'phone':               booking.get('phone', ''),
            'branch':              booking.get('branch', ''),
            'service':             booking.get('service', ''),
            'appointment_date':    booking.get('date', ''),
            'appointment_time':    booking.get('time', ''),
            'overall_rating':      int(overall_rating),
            'staff_rating':        int(category.get('staff', 0)) or None,
            'cleanliness_rating':  int(category.get('cleanliness', 0)) or None,
            'waiting_rating':      int(category.get('waiting', 0)) or None,
            'treatment_rating':    int(category.get('treatment', 0)) or None,
            'recommend':           recommend,
            'comment':             comment,
            'submitted_at':        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }

        feedback_list.append(feedback_entry)
        save_json(FEEDBACK_FILE, feedback_list)
        print(f'[FEEDBACK] Saved for {feedback_entry["patient_name"]} — {overall_rating}★')

        return jsonify({'status': 'success'})

    except Exception as e:
        print(f'Feedback error: {e}')
        return jsonify({'status': 'error', 'message': 'An error occurred. Please try again.'}), 500


# ── Admin Routes ───────────────────────────────────────────────────────────

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect('/admin')
        else:
            error = 'Invalid username or password. Please try again.'
    return render_template('admin_login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect('/admin/login')


@app.route('/admin')
@admin_required
def admin_dashboard():
    bookings      = load_json(BOOKINGS_FILE)
    messages      = load_json(MESSAGES_FILE)
    payments      = load_json(PAYMENTS_FILE)
    feedback_list = load_json(FEEDBACK_FILE)
    total_revenue = sum(float(p.get('amount', 0)) for p in payments if p.get('payment_status') == 'paid')
    total_balance = sum(float(p.get('balance', 0)) for p in payments)
    return render_template('admin_dashboard.html',
                           bookings=bookings,
                           messages=messages,
                           payments=payments,
                           feedback_list=feedback_list,
                           services=SERVICES,
                           total_revenue=total_revenue,
                           total_balance=total_balance)


@app.route('/admin/update-booking/<int:index>', methods=['POST'])
@admin_required
def update_booking(index):
    bookings = load_json(BOOKINGS_FILE)
    if 0 <= index < len(bookings):
        old_status = bookings[index].get('status')
        new_status = request.form.get('status', 'pending')
        bookings[index]['status'] = new_status
        save_json(BOOKINGS_FILE, bookings)
        booking = bookings[index]
        if new_status != old_status:
            if new_status == 'confirmed':
                sms_booking_confirmed(booking)
            elif new_status == 'cancelled':
                sms_booking_cancelled(booking)
            elif new_status == 'done':
                sms_booking_done(booking)
        print(f'Updated booking index={index} to status={new_status}')
    else:
        print(f'Invalid booking index: {index}, total={len(bookings)}')
    return redirect('/admin')


@app.route('/admin/update-message/<int:index>', methods=['POST'])
@admin_required
def update_message(index):
    messages = load_json(MESSAGES_FILE)
    if 0 <= index < len(messages):
        messages[index]['status'] = request.form.get('status', 'new')
        save_json(MESSAGES_FILE, messages)
    return redirect('/admin')


@app.route('/admin/delete-message/<int:index>', methods=['POST'])
@admin_required
def delete_message(index):
    """Permanently delete a message by its reverse-display index."""
    try:
        messages = load_json(MESSAGES_FILE)
        actual_index = len(messages) - 1 - index
        if 0 <= actual_index < len(messages):
            deleted = messages.pop(actual_index)
            save_json(MESSAGES_FILE, messages)
            print(f'[MESSAGE] Deleted message from {deleted.get("first_name","")} {deleted.get("last_name","")}')
        else:
            print(f'[MESSAGE] Invalid delete index: display={index}, actual={actual_index}')
    except Exception as e:
        print(f'[MESSAGE] Delete error: {e}')
    return redirect('/admin')


@app.route('/admin/note-message/<int:index>', methods=['POST'])
@admin_required
def note_message(index):
    """Save an internal admin note on a message."""
    try:
        messages = load_json(MESSAGES_FILE)
        actual_index = len(messages) - 1 - index
        if 0 <= actual_index < len(messages):
            messages[actual_index]['admin_note'] = request.form.get('admin_note', '').strip()
            save_json(MESSAGES_FILE, messages)
            print(f'[MESSAGE] Note saved for index={actual_index}')
    except Exception as e:
        print(f'[MESSAGE] Note error: {e}')
    return redirect('/admin')


@app.route('/admin/add-payment', methods=['POST'])
@admin_required
def add_payment():
    try:
        amount_paid  = float(request.form.get('amount', '0') or 0)
        total_amount = float(request.form.get('total_amount', '0') or 0)
        balance      = max(0, total_amount - amount_paid)
        payment = {
            'patient_name':   request.form.get('patient_name', ''),
            'service':        request.form.get('service', ''),
            'amount':         str(amount_paid),
            'total_amount':   str(total_amount),
            'balance':        str(balance),
            'method':         request.form.get('method', 'Cash'),
            'date':           request.form.get('date', ''),
            'reference':      request.form.get('reference', ''),
            'notes':          request.form.get('notes', ''),
            'payment_status': request.form.get('payment_status', 'paid'),
        }
        payments = load_json(PAYMENTS_FILE)
        payments.append(payment)
        save_json(PAYMENTS_FILE, payments)
    except Exception as e:
        print(f'Payment error: {e}')
    return redirect('/admin')


@app.route('/admin/update-payment/<int:index>', methods=['POST'])
@admin_required
def update_payment(index):
    """
    Edit an existing payment record.
    `index` is loop.revindex0 from Jinja (payments displayed in reverse),
    so we convert back to the real list position.
    """
    try:
        payments = load_json(PAYMENTS_FILE)
        actual_index = len(payments) - 1 - index
        if 0 <= actual_index < len(payments):
            total_amount = float(request.form.get('total_amount', '0') or 0)
            amount_paid  = float(request.form.get('amount', '0') or 0)
            balance      = max(0, total_amount - amount_paid)
            payments[actual_index].update({
                'patient_name':   request.form.get('patient_name', '').strip(),
                'service':        request.form.get('service', '').strip(),
                'total_amount':   str(total_amount),
                'amount':         str(amount_paid),
                'balance':        str(balance),
                'method':         request.form.get('method', 'Cash').strip(),
                'date':           request.form.get('date', '').strip(),
                'reference':      request.form.get('reference', '').strip(),
                'notes':          request.form.get('notes', '').strip(),
                'payment_status': request.form.get('payment_status', 'paid').strip(),
            })
            save_json(PAYMENTS_FILE, payments)
            print(f'[PAYMENT] Updated index={actual_index} ({payments[actual_index]["patient_name"]})')
        else:
            print(f'[PAYMENT] Invalid index: display={index}, actual={actual_index}, total={len(payments)}')
    except Exception as e:
        print(f'[PAYMENT] Update error: {e}')
    return redirect('/admin')


# ── API Routes ─────────────────────────────────────────────────────────────

@app.route('/api/booked-slots')
def booked_slots():
    branch = request.args.get('branch', '')
    bookings = load_json(BOOKINGS_FILE)
    ALL_TIMES = ['9:00 AM', '10:00 AM', '11:00 AM', '1:00 PM',
                 '2:00 PM', '3:00 PM',  '4:00 PM',  '5:00 PM']
    slots = {}
    for b in bookings:
        if b.get('status') in ('confirmed', 'done'):
            if branch and b.get('branch') != branch:
                continue
            d = b.get('date', '')
            t = b.get('time', '')
            if d:
                slots.setdefault(d, set()).add(t)
    booked_times = {d: list(v) for d, v in slots.items()}
    fully_booked = [d for d, times in slots.items()
                    if all(t in times for t in ALL_TIMES)]
    return jsonify({'booked_times': booked_times, 'fully_booked': fully_booked})


@app.route('/api/check-status')
def check_status():
    name       = request.args.get('name', '').strip().lower()
    phone      = request.args.get('phone', '').strip()
    patient_id = request.args.get('patient_id', '').strip().upper()
    bookings   = load_json(BOOKINGS_FILE)
    matches    = []
    for b in bookings:
        full_name = f"{b.get('first_name', '')} {b.get('last_name', '')}".strip().lower()
        name_match = full_name == name
        phone_match = b.get('phone', '').strip() == phone
        pid_match = b.get('patient_id', '').strip().upper() == patient_id if patient_id else True
        if name_match and phone_match and pid_match:
            matches.append(b)
    return jsonify({'appointments': matches})

# ── Debug ──────────────────────────────────────────────────────────────────

@app.route('/debug/bookings')
def debug_bookings():
    return jsonify(load_json(BOOKINGS_FILE))

# ──────────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    app.run(debug=True)
