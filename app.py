
from email import message
import os
import pickle
import numpy as np
from flask import Flask, render_template, request, redirect, session , send_file
from io import BytesIO
from openpyxl import Workbook
from functools import wraps
from flask import Flask
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing.sequence import pad_sequences
from dotenv import load_dotenv
from saved_models_.preprocessing import clean_text
import sqlite3
import uuid
from datetime import datetime
import tensorflow as tf

# Initialize Flask application
app = Flask(__name__)
load_dotenv()

app.secret_key = os.getenv("SECRET_KEY")


# Define model folder path
MODEL_DIR = "saved_models_"

DATABASE = os.getenv("DATABASE_PATH", "database.db")


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_table():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            order_id TEXT NOT NULL,
            message TEXT NOT NULL,
            predicted_intent TEXT NOT NULL,
            confidence REAL,
            status TEXT DEFAULT 'Open',
            created_at TEXT
        )
    """)

    conn.commit()
    conn.close()


create_table()
def insert_dummy_data():

    conn = get_db_connection()

    demo_tickets = [
        (
            "TKT-DEMO001",
            "Priya Sharma",
            "ORD10001",
            "I received the wrong product and want a replacement",
            "order_modification",
            90.4,
            "Open",
            "2026-12-18 10:30:00"
        ),
        (
            "TKT-DEMO002",
            "Rahul Patil",
            "ORD10002",
            "I want to cancel my order",
            "order_cancellation",
            96.2,
            "In Progress",
            "2026-12-18 11:15:00"
        ),
        (
            "TKT-DEMO003",
            "Ananya Desai",
            "ORD10003",
            "I want to know whether I am eligible for a refund",
            "return_refund",
            94.5,
            "Resolved",
            "2026-12-19 09:20:00"
        ),
        (
            "TKT-DEMO004",
            "Amit Kulkarni",
            "ORD10004",
            "I need to update my delivery address",
            "account_management",
            98.1,
            "Open",
            "2026-12-19 12:00:00"
        ),
        (
            "TKT-DEMO005",
            "Neha Joshi",
            "ORD10005",
            "I need a copy of my purchase invoice",
            "invoice_lookup",
            95.7,
            "In Progress",
            "2026-12-20 14:30:00"
        )
    ]

    conn.executemany("""
        INSERT OR IGNORE INTO tickets (
            ticket_id,
            customer_name,
            order_id,
            message,
            predicted_intent,
            confidence,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, demo_tickets)

    conn.commit()
    conn.close()


insert_dummy_data()

tf.config.threading.set_intra_op_parallelism_threads(1)
tf.config.threading.set_inter_op_parallelism_threads(1)
# Load trained LSTM model
model = load_model(
    os.path.join(MODEL_DIR, "model.keras")
)


# Load tokenizer
with open(os.path.join(MODEL_DIR, "tokenizer.pkl"), "rb") as file:
    tokenizer = pickle.load(file)


# Load label encoder
with open(os.path.join(MODEL_DIR, "label_encoder.pkl"), "rb") as file:
    label_encoder = pickle.load(file)


# Load configuration
with open(os.path.join(MODEL_DIR, "config.pkl"), "rb") as file:
    config = pickle.load(file)


# Extract configuration values
max_len = config["max_len"]


print("Flask application initialized!")
print("LSTM model loaded successfully!")
print("Intent classes:", label_encoder.classes_)



def predict_intent(text):
    print("STEP 1: Cleaning text", flush=True)
    cleaned_text = clean_text(text)

    print("STEP 2: Tokenizing text", flush=True)
    sequence = tokenizer.texts_to_sequences([cleaned_text])

    print("STEP 3: Padding sequence", flush=True)
    padded_sequence = pad_sequences(
        sequence,
        maxlen=max_len,
        padding="post",
        truncating="post"
    )

    print("STEP 4: Calling LSTM model", flush=True)
    prediction = model(padded_sequence, training=False).numpy()

    print("STEP 5: Model prediction completed", flush=True)

    predicted_index = np.argmax(prediction, axis=1)[0]
    predicted_intent = label_encoder.inverse_transform([predicted_index])[0]
    confidence = float(np.max(prediction) * 100)

    return predicted_intent, confidence


from flask import render_template

@app.route("/")
def home():
    return render_template("index.html")



@app.route("/submit", methods=["POST"])
def submit():
    print("SUBMIT ROUTE STARTED", flush=True)

    # Get customer details
    customer_name = request.form["customer_name"]
    order_id = request.form["order_id"]
    message = request.form["message"]

    # Predict intent using LSTM
    print("PREDICTION STARTED", flush=True)

    predicted_intent, confidence = predict_intent(message)

    print("PREDICTION FINISHED", flush=True)
    print("Predicted Intent:", predicted_intent, flush=True)

    # Generate unique ticket ID
    ticket_id = "TKT-" + uuid.uuid4().hex[:8].upper()

    # Get current date and time
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Save complaint in SQLite
    conn = get_db_connection()

    conn.execute("""
        INSERT INTO tickets (
            ticket_id,
            customer_name,
            order_id,
            message,
            predicted_intent,
            confidence,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        ticket_id,
        customer_name,
        order_id,
        message,
        predicted_intent,
        confidence,
        "Open",
        created_at
    ))

    conn.commit()
    conn.close()

    # Display confirmation
    
    return render_template(
        "success.html",
        ticket_id=ticket_id,
        customer_name=customer_name,
        order_id=order_id,
        predicted_intent=predicted_intent,
        confidence=confidence
    )



@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect("/login")

    conn = get_db_connection()

    tickets = conn.execute(
        "SELECT * FROM tickets ORDER BY created_at DESC"
    ).fetchall()

    total_tickets = len(tickets)

    open_tickets = sum(
        1 for ticket in tickets if ticket["status"] == "Open"
    )

    in_progress_tickets = sum(
        1 for ticket in tickets if ticket["status"] == "In Progress"
    )

    resolved_tickets = sum(
        1 for ticket in tickets if ticket["status"] == "Resolved"
    )

    conn.close()

    return render_template(
        "admin.html",
        tickets=tickets,
        total_tickets=total_tickets,
        open_tickets=open_tickets,
        in_progress_tickets=in_progress_tickets,
        resolved_tickets=resolved_tickets
    )
    
    
    
@app.route("/download/<category>")
def download_category(category):

    # Check admin login
    if not session.get("admin"):
        return redirect("/login")

    # Allowed categories
    allowed_categories = [
        "account_management",
        "invoice_lookup",
        "order_cancellation",
        "order_modification",
        "return_refund"
    ]

    if category not in allowed_categories:
        return "Invalid category", 400

    # Fetch category-wise tickets from database
    conn = get_db_connection()

    tickets = conn.execute("""
        SELECT ticket_id, customer_name, order_id,
               message, predicted_intent, confidence,
               status, created_at
        FROM tickets
        WHERE predicted_intent = ?
        ORDER BY created_at DESC
    """, (category,)).fetchall()

    conn.close()

    # Create Excel workbook
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Customer Tickets"

    # Add column headings
    headers = [
        "Ticket ID",
        "Customer Name",
        "Order ID",
        "Complaint",
        "Predicted Category",
        "Confidence (%)",
        "Status",
        "Created At"
    ]

    sheet.append(headers)

    # Add ticket records
    for ticket in tickets:
        sheet.append([
            ticket["ticket_id"],
            ticket["customer_name"],
            ticket["order_id"],
            ticket["message"],
            ticket["predicted_intent"],
            ticket["confidence"],
            ticket["status"],
            ticket["created_at"]
        ])

    # Prepare Excel file for download
    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name=f"{category}_tickets.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    

@app.route("/update_status", methods=["POST"])
def update_status():
    if not session.get("admin"):
       return redirect("/login")

    ticket_id = request.form["ticket_id"]
    new_status = request.form["status"]

    allowed_statuses = ["Open", "In Progress", "Resolved"]

    if new_status not in allowed_statuses:
        return "Invalid status", 400

    conn = get_db_connection()

    conn.execute(
        "UPDATE tickets SET status = ? WHERE ticket_id = ?",
        (new_status, ticket_id)
    )

    conn.commit()
    conn.close()

    return redirect("/admin")




@app.route("/track", methods=["GET", "POST"])
def track():

    ticket = None
    searched = False

    if request.method == "POST":

        ticket_id = request.form["ticket_id"].strip()

        conn = get_db_connection()

        ticket = conn.execute(
            "SELECT * FROM tickets WHERE ticket_id = ?",
            (ticket_id,)
        ).fetchone()

        conn.close()

        searched = True

    return render_template(
        "track.html",
        ticket=ticket,
        searched=searched
    )

@app.route("/login", methods=["GET", "POST"])
def login():

    error = None

    if request.method == "POST":

        email = request.form["email"].strip()
        password = request.form["password"]

        admin_email = os.getenv("ADMIN_EMAIL")
        admin_password = os.getenv("ADMIN_PASSWORD")

        if email == admin_email and password == admin_password:

            session["admin"] = True
            return redirect("/admin")

        else:
            error = "Invalid email or password!"

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():

    session.pop("admin", None)

    return redirect("/login")












if __name__ == "__main__":
    app.run(debug=False)