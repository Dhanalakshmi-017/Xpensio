from flask import Flask, render_template, request, redirect, session, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
import random
import bcrypt
import datetime
import schedule
import time
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.secret_key = "secretkey"

# Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
db = SQLAlchemy(app)

# Mail Config (Use your Gmail app password)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your_email@gmail.com'
app.config['MAIL_PASSWORD'] = 'your_app_password'
mail = Mail(app)

# ---------------- DATABASE MODELS ----------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100))
    password = db.Column(db.String(200))

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    amount = db.Column(db.Float)
    category = db.Column(db.String(50))
    date = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# ---------------- OTP LOGIN ----------------

@app.route('/', methods=['GET','POST'])
def login():
    if request.method == "POST":
        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()
        if user and bcrypt.checkpw(password.encode(), user.password.encode()):
            otp = random.randint(1000,9999)
            session['otp'] = str(otp)
            session['email'] = email

            msg = Message("Your OTP", sender=app.config['MAIL_USERNAME'], recipients=[email])
            msg.body = f"Your OTP is {otp}"
            mail.send(msg)

            return redirect('/verify')

    return render_template("login.html")

@app.route('/verify', methods=['GET','POST'])
def verify():
    if request.method == "POST":
        entered = request.form['otp']
        if entered == session['otp']:
            return redirect('/dashboard')
    return render_template("otp.html")

# ---------------- DASHBOARD ----------------

@app.route('/dashboard', methods=['GET','POST'])
def dashboard():
    user = User.query.filter_by(email=session['email']).first()

    if request.method == "POST":
        amount = float(request.form['amount'])
        category = request.form['category']

        new_expense = Expense(user_id=user.id, amount=amount, category=category)
        db.session.add(new_expense)
        db.session.commit()

    expenses = Expense.query.filter_by(user_id=user.id).all()
    total = sum([e.amount for e in expenses])

    return render_template("dashboard.html", expenses=expenses, total=total)

# ---------------- DAILY REMINDER ----------------

def daily_reminder():
    users = User.query.all()
    for user in users:
        msg = Message("Daily Expense Reminder",
                      sender=app.config['MAIL_USERNAME'],
                      recipients=[user.email])
        msg.body = "Don't forget to log today's expenses!"
        mail.send(msg)

schedule.every().day.at("20:00").do(daily_reminder)

# ---------------- MONTHLY PDF REPORT ----------------

@app.route('/report')
def generate_report():
    user = User.query.filter_by(email=session['email']).first()
    expenses = Expense.query.filter_by(user_id=user.id).all()

    file = "monthly_report.pdf"
    doc = SimpleDocTemplate(file)
    elements = []

    styles = getSampleStyleSheet()
    elements.append(Paragraph("Monthly Expense Report", styles['Heading1']))
    elements.append(Spacer(1,0.5*inch))

    total = 0
    for e in expenses:
        elements.append(Paragraph(f"{e.category} - ₹{e.amount}", styles['Normal']))
        total += e.amount

    elements.append(Spacer(1,0.5*inch))
    elements.append(Paragraph(f"Total: ₹{total}", styles['Heading2']))

    doc.build(elements)

    return send_file(file, as_attachment=True)

# ---------------- RUN ----------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(debug=True)
