print("🔥 CORRECT APP FILE IS RUNNING 🔥")

from flask import Flask, render_template, request, redirect, session, send_file
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date, timedelta
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from openai import OpenAI
import io
import os
from twilio.rest import Client
from apscheduler.schedulers.background import BackgroundScheduler

def auto_reminder():
    with app.app_context():
        print("⏰ AUTO REMINDER RUNNING...")
        run_reminders()

scheduler = BackgroundScheduler()
scheduler.add_job(auto_reminder, 'interval', minutes=10)
scheduler.start()
from datetime import datetime


account_sid = "YOUR_TWILIO_SID"
auth_token = "YOUR_TWILIO_TOKEN"

twilio_client = Client(account_sid, auth_token)
def send_reminder(phone, message):

    twilio_client.messages.create(
        body=message,
        from_='YOUR_TWILIO_NUMBER',
        to='+91' + phone
    )


# ✅ CREATE FLASK APP FIRST
app = Flask(__name__)
app.secret_key = "supersecretkey"
from flask_mail import Mail, Message

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'pawarshashank222@gmail.com'
app.config['MAIL_PASSWORD'] = 'slvlhoccuewanqgp'

mail = Mail(app)
def send_email(to_email, message):

    msg = Message(
        subject="ClinicSync Appointment Reminder",
        sender=app.config['MAIL_USERNAME'],
        recipients=[to_email]
    )

    msg.body = message
    mail.send(msg)


# ✅ Upload folder setup
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)


# ✅ OpenAI client
client = OpenAI(api_key="YOUR_API_KEY")


# MySQL Config
app.config['MYSQL_HOST'] = '127.0.0.1'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'Satara@123'
app.config['MYSQL_DB'] = 'clinicsync'

mysql = MySQL(app)

@app.route('/')
def home():
    return redirect('/login')


@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        clinic_name = request.form['clinic_name']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        cur = mysql.connection.cursor()

        # Create clinic
        cur.execute(
            "INSERT INTO clinics (clinic_name, email, password) VALUES (%s,%s,%s)",
            (clinic_name, email, password)
        )
        mysql.connection.commit()

        clinic_id = cur.lastrowid

        # Create admin user
        cur.execute(
            "INSERT INTO users (clinic_id, name, email, password, role) VALUES (%s,%s,%s,%s,%s)",
            (clinic_id, clinic_name, email, password, 'admin')
        )
        mysql.connection.commit()

        cur.close()
        return redirect('/login')

    return render_template("register.html")

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()

        if user and check_password_hash(user[4], password):
            session['user_id'] = user[0]
            session['clinic_id'] = user[1]
            session['role'] = user[5]
            return redirect('/dashboard')

        return "Invalid Credentials"

    return render_template("login.html")
from datetime import date, timedelta

@app.route('/dashboard')
def dashboard():
    if 'clinic_id' not in session:
        return redirect('/')

    clinic_id = session['clinic_id']
    cur = mysql.connection.cursor()

    # Clinic name
    cur.execute("SELECT clinic_name FROM clinics WHERE id=%s", (clinic_id,))
    clinic = cur.fetchone()

    # Doctors
    cur.execute("SELECT id, name, specialization FROM doctors WHERE clinic_id=%s", (clinic_id,))
    doctors = cur.fetchall()

    # Patients
    cur.execute("SELECT id, name, phone FROM patients WHERE clinic_id=%s", (clinic_id,))
    patients = cur.fetchall()

    # Dates
    today = date.today()
    tomorrow = today + timedelta(days=1)

    # Auto mark missed
    cur.execute("""
        UPDATE appointments
        SET status='Missed'
        WHERE clinic_id=%s
        AND appointment_date < %s
        AND status='Scheduled'
    """, (clinic_id, today))
    mysql.connection.commit()

    # Today appointments
    cur.execute("""
        SELECT d.name, p.name, a.appointment_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        WHERE a.clinic_id=%s 
        AND a.appointment_date=%s 
        AND a.status='Scheduled'
    """, (clinic_id, today))
    today_appointments = cur.fetchall()

    

    # Tomorrow appointments
    cur.execute("""
        SELECT d.name, p.name, p.phone, a.appointment_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        WHERE a.clinic_id=%s 
        AND a.appointment_date=%s 
        AND a.status='Scheduled'
    """, (clinic_id, tomorrow))

    tomorrow_appointments = cur.fetchall()

     
        # send_reminder(phone, message)

    # Missed appointments
    cur.execute("""
        SELECT d.name, p.name, a.appointment_date, a.appointment_time
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        WHERE a.clinic_id=%s
        AND a.status='Missed'
        ORDER BY a.appointment_date DESC
    """, (clinic_id,))
    missed_appointments = cur.fetchall()

    # All appointments
    cur.execute("""
        SELECT a.id, d.name, p.name, a.appointment_date, a.appointment_time, a.status
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        WHERE a.clinic_id=%s
        ORDER BY a.appointment_date DESC
    """, (clinic_id,))
    appointments = cur.fetchall()

    cur.close()

    return render_template(
        "dashboard.html",
        clinic_name=clinic[0],
        doctors=doctors,
        patients=patients,
        appointments=appointments,
        today_appointments=today_appointments,
        tomorrow_appointments=tomorrow_appointments,
        missed_appointments=missed_appointments,
        today=today,
        tomorrow=tomorrow
    )


@app.route('/add_doctor', methods=['GET','POST'])
def add_doctor():
    if 'clinic_id' not in session:
        return redirect('/')

    if session.get('role') != 'admin':
        return "Access Denied"

    clinic_id = session['clinic_id']

    if request.method == 'POST':
        name = request.form['name']
        specialization = request.form['specialization']
        phone = request.form['phone']
        email = request.form['email']
        experience = request.form['experience']

        cur = mysql.connection.cursor()

        # Prevent duplicate doctor (same name in same clinic)
        cur.execute("""
            SELECT * FROM doctors 
            WHERE name=%s AND clinic_id=%s
        """, (name, clinic_id))

        existing = cur.fetchone()

        if existing:
            cur.close()
            return "Doctor already exists!"

        cur.execute("""
            INSERT INTO doctors
            (clinic_id, name, specialization, phone, email, experience)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (clinic_id, name, specialization, phone, email, experience))

        mysql.connection.commit()
        cur.close()

        return redirect('/dashboard')

    return render_template("add_doctor.html") 
@app.route('/add_patient', methods=['GET','POST'])
def add_patient():
    if 'clinic_id' not in session:
        return redirect('/')

    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']
        email = request.form['email']
        clinic_id = session['clinic_id']

        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO patients(clinic_id,name,phone,email) VALUES(%s,%s,%s,%s)",
            (clinic_id,name,phone,email)
        )
        mysql.connection.commit()
        cur.close()

        return redirect('/dashboard')

    # ✅ ADD THIS
    return render_template("add_patient.html")

    return render_template("add_patient.html")
@app.route('/add_appointment', methods=['GET','POST'])
def add_appointment():
    if 'clinic_id' not in session:
        return redirect('/')

    clinic_id = session['clinic_id']
    cur = mysql.connection.cursor()

    if request.method == 'POST':
        doctor_id = request.form['doctor_id']
        patient_id = request.form['patient_id']
        appointment_date = request.form['appointment_date']
        appointment_time = request.form['appointment_time']

        # ✅ Check if slot already booked
        cur.execute("""
            SELECT * FROM appointments
            WHERE doctor_id=%s
            AND appointment_date=%s
            AND appointment_time=%s
            AND status='Scheduled'
        """, (doctor_id, appointment_date, appointment_time))

        existing = cur.fetchone()

        if existing:
            cur.close()
            return "❌ Time slot already booked!"

        # ✅ Insert if free
        cur.execute("""
            INSERT INTO appointments
            (clinic_id, doctor_id, patient_id, appointment_date, appointment_time, status)
            VALUES (%s,%s,%s,%s,%s,'Scheduled')
        """, (clinic_id, doctor_id, patient_id, appointment_date, appointment_time))

        mysql.connection.commit()
        cur.close()

        return redirect('/dashboard')

    # GET request
    cur.execute("SELECT id, name FROM doctors WHERE clinic_id=%s", (clinic_id,))
    doctors = cur.fetchall()

    cur.execute("SELECT id, name FROM patients WHERE clinic_id=%s", (clinic_id,))
    patients = cur.fetchall()

    cur.close()

    return render_template("add_appointment.html",
                           doctors=doctors,
                           patients=patients)
@app.route('/complete/<int:id>')
def complete_appointment(id):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE appointments SET status='Completed' WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect('/dashboard')


@app.route('/cancel/<int:id>')
def cancel_appointment(id):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE appointments SET status='Cancelled' WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect('/dashboard')
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')
@app.route('/manage_users')
def manage_users():
    if 'clinic_id' not in session:
        return redirect('/')

    if session.get('role') != 'admin':
        return "Access Denied"

    clinic_id = session['clinic_id']
    cur = mysql.connection.cursor()

    cur.execute("SELECT id, name, email, role FROM users WHERE clinic_id=%s", (clinic_id,))
    users = cur.fetchall()
    cur.close()

    return render_template("manage_users.html", users=users)
@app.route('/delete_user/<int:user_id>')
def delete_user(user_id):
    if 'clinic_id' not in session:
        return redirect('/')

    if session.get('role') != 'admin':
        return "Access Denied"

    clinic_id = session['clinic_id']

    cur = mysql.connection.cursor()

    # Prevent deleting yourself (important SaaS rule)
    if user_id == session['user_id']:
        cur.close()
        return "You cannot delete yourself."

    # Delete only within same clinic (multi-tenant safety)
    cur.execute("DELETE FROM users WHERE id=%s AND clinic_id=%s",
                (user_id, clinic_id))
    mysql.connection.commit()
    cur.close()

    return redirect('/manage_users')
@app.route('/generate')
def generate():
    from werkzeug.security import generate_password_hash
    return generate_password_hash("newpassword123")
    
@app.route('/add_user', methods=['GET', 'POST'])
def add_user():
    if 'clinic_id' not in session:
        return redirect('/')

    if session.get('role') != 'admin':
        return "Access Denied"

    clinic_id = session['clinic_id']

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        role = request.form['role']

        cur = mysql.connection.cursor()

        # Check duplicate email
        cur.execute("SELECT id FROM users WHERE email=%s", (email,))
        existing = cur.fetchone()

        if existing:
            cur.close()
            return "Email already exists!"

        cur.execute("""
            INSERT INTO users (clinic_id, name, email, password, role)
            VALUES (%s,%s,%s,%s,%s)
        """, (clinic_id, name, email, password, role))

        mysql.connection.commit()
        cur.close()

        return redirect('/manage_users')

    return render_template("add_user.html")
@app.route('/add_report/<int:appointment_id>', methods=['GET','POST'])
def add_report(appointment_id):

    if 'clinic_id' not in session:
        return redirect('/')

    cur = mysql.connection.cursor()

    # Get appointment details
    cur.execute("""
    SELECT patient_id, doctor_id, appointment_date
    FROM appointments
    WHERE id=%s
    """, (appointment_id,))

    appt = cur.fetchone()

    if request.method == 'POST':

        symptoms = request.form['symptoms']
        diagnosis = request.form['diagnosis']
        prescription = request.form['prescription']
        notes = request.form['notes']

        # 🔹 LAB REPORT UPLOAD START
        file = request.files['lab_report']
        filename = None

        if file and file.filename != "":
            filename = file.filename
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
        # 🔹 LAB REPORT UPLOAD END

        cur.execute("""
        INSERT INTO patient_reports
        (clinic_id, patient_id, doctor_id, visit_date, symptoms, diagnosis, prescription, notes, lab_report)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            session['clinic_id'],
            appt[0],
            appt[1],
            appt[2],
            symptoms,
            diagnosis,
            prescription,
            notes,
            filename
        ))

        mysql.connection.commit()
        cur.close()

        return redirect('/dashboard')

    return render_template("add_report.html")
@app.route('/patient_history/<int:patient_id>')
def patient_history(patient_id):

    cur = mysql.connection.cursor()

    cur.execute("""
    SELECT visit_date, symptoms, diagnosis, prescription, notes
    FROM patient_reports
    WHERE patient_id=%s
    ORDER BY visit_date DESC
    """, (patient_id,))

    reports = cur.fetchall()

    cur.close()

    return render_template(
        "patient_history.html",
        reports=reports,
        patient_id=patient_id
    )

@app.route('/download_report/<int:patient_id>')
def download_report(patient_id):

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT visit_date, symptoms, diagnosis, prescription, notes
        FROM patient_reports
        WHERE patient_id=%s
        ORDER BY visit_date DESC
    """, (patient_id,))
    
    reports = cur.fetchall()
    cur.close()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)

    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph("Patient Medical Report", styles['Title']))
    elements.append(Spacer(1,20))

    for r in reports:
        text = f"""
        Date: {r[0]} <br/>
        Symptoms: {r[1]} <br/>
        Diagnosis: {r[2]} <br/>
        Prescription: {r[3]} <br/>
        Notes: {r[4]} <br/><br/>
        """
        elements.append(Paragraph(text, styles['Normal']))
        elements.append(Spacer(1,10))

    doc.build(elements)

    buffer.seek(0)

    return send_file(buffer,
                     as_attachment=True,
                     download_name="patient_report.pdf",
                     mimetype='application/pdf')
@app.route('/ai_suggest', methods=['POST'])
def ai_suggest():

    symptoms = request.form['symptoms']

    suggestion = get_ai_medicine_suggestion(symptoms)

    return suggestion
@app.route('/run_reminders')
def run_reminders():

    if 'clinic_id' not in session:
        return redirect('/')

    clinic_id = session['clinic_id']
    cur = mysql.connection.cursor()

    cur.execute("""
    SELECT a.id, d.name, p.name, p.email, a.appointment_date, a.appointment_time,
           a.reminder_12_sent, a.reminder_2_sent
    FROM appointments a
    JOIN doctors d ON a.doctor_id = d.id
    JOIN patients p ON a.patient_id = p.id
    WHERE a.clinic_id=%s 
    AND a.status='Scheduled'
    """, (clinic_id,))

    appointments = cur.fetchall()

    print("🚀 RUN REMINDER ROUTE HIT")
    print("Appointments:", appointments)

    # ✅ EVERYTHING BELOW MUST BE INDENTED
    for appt in appointments:
        appt_id = appt[0]
        doctor = appt[1]
        patient = appt[2]
        email = appt[3]
        appt_date = appt[4]
        appt_time = appt[5]
        reminder_12_sent = appt[6]
        reminder_2_sent = appt[7]

        appt_time = (datetime.min + appt_time).time()

        appointment_datetime = datetime.combine(appt_date, appt_time)
        now = datetime.now()

        hours_left = (appointment_datetime - now).total_seconds() / 3600

        print(f"⏳ {patient} → {hours_left} hours left")

        # 12 hour reminder
        if 11.5 <= hours_left <= 12.5 and not reminder_12_sent:
            message = f"""
Hello {patient},

Reminder: You have an appointment in 12 hours
with Dr. {doctor} at {appt_time}.
"""
            send_email(email, message)

            cur.execute("""
            UPDATE appointments 
            SET reminder_12_sent=TRUE 
            WHERE id=%s
            """, (appt_id,))
            mysql.connection.commit()

            print("📧 12hr Email sent to:", email)

        # 2 hour reminder
        elif 1.5 <= hours_left <= 2.5 and not reminder_2_sent:
            message = f"""
Hello {patient},

Reminder: You have an appointment in 2 hours
with Dr. {doctor} at {appt_time}.
"""
            send_email(email, message)

            cur.execute("""
            UPDATE appointments 
            SET reminder_2_sent=TRUE 
            WHERE id=%s
            """, (appt_id,))
            mysql.connection.commit()

            print("📧 2hr Email sent to:", email)

    cur.close()
    return "Reminders checked"
@app.route('/delete_appointment/<int:id>')
def delete_appointment(id):
    if 'clinic_id' not in session:
        return redirect('/')

    cur = mysql.connection.cursor()

    cur.execute("""
DELETE FROM appointments 
WHERE id=%s AND status!='Scheduled'
""", (id,))
    mysql.connection.commit()
    cur.close()

    return redirect('/dashboard')
@app.route('/edit_doctor/<int:id>', methods=['GET', 'POST'])
def edit_doctor(id):
    if 'clinic_id' not in session:
        return redirect('/')

    cur = mysql.connection.cursor()

    if request.method == 'POST':
        name = request.form['name']
        specialization = request.form['specialization']

        cur.execute("""
            UPDATE doctors 
            SET name=%s, specialization=%s
            WHERE id=%s AND clinic_id=%s
        """, (name, specialization, id, session['clinic_id']))

        mysql.connection.commit()
        cur.close()
        return redirect('/dashboard')

    # GET → load existing data
    cur.execute("SELECT name, specialization FROM doctors WHERE id=%s", (id,))
    doctor = cur.fetchone()
    cur.close()

    return render_template("edit_doctor.html", doctor=doctor, id=id)
@app.route('/edit_patient/<int:id>', methods=['GET', 'POST'])
def edit_patient(id):
    if 'clinic_id' not in session:
        return redirect('/')

    cur = mysql.connection.cursor()

    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']

        cur.execute("""
            UPDATE patients 
            SET name=%s, phone=%s
            WHERE id=%s AND clinic_id=%s
        """, (name, phone, id, session['clinic_id']))

        mysql.connection.commit()
        cur.close()
        return redirect('/dashboard')

    cur.execute("SELECT name, phone FROM patients WHERE id=%s", (id,))
    patient = cur.fetchone()
    cur.close()

    return render_template("edit_patient.html", patient=patient, id=id)

if __name__ == "__main__":
    app.run(debug=True)