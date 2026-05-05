import os
import json
import time
import secrets
import hashlib
from flask import Flask, render_template, request, redirect, url_for, session, flash

APP_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, template_folder=APP_DIR, static_folder=APP_DIR, static_url_path="/static")
app.secret_key = "super_secret_key_for_flask_sessions"

OTP_EXPIRY_SECONDS = 5 * 60

# --- MOCK BLOCKCHAIN DATA ---
import json

BASE_DIR = os.path.dirname(APP_DIR)
DB_FILE = os.path.join(BASE_DIR, "mock_db.json")

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def load_db():
    db = {"users": {}, "transactions": []}
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            db = json.load(f)
            
    # Seed default users if missing so transfers work!
    if "alice" not in db["users"]:
        db["users"]["alice"] = {"passwordHash": hash_password("password123"), "balance": 50000}
    if "bob" not in db["users"]:
        db["users"]["bob"] = {"passwordHash": hash_password("password123"), "balance": 10000}
        save_db(db) # Save immediately
        
    return db

def save_db(db):
    with open(DB_FILE, "w") as f:
        json.dump(db, f)

mock_db = load_db()
MOCK_USERS = mock_db["users"]
MOCK_TRANSACTIONS = mock_db["transactions"]
USER_TRANSFER_HISTORY = {}


@app.route("/", methods=["GET", "POST"])
def home():
    return redirect(url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").lower().strip()
        password = request.form.get("password") or ""

        if not username or not password:
            flash("Username and password required")
            return redirect(url_for("register"))

        if username in MOCK_USERS:
            flash("Username is already taken.")
            return redirect(url_for("register"))

        hashed_pwd = hash_password(password)
        MOCK_USERS[username] = {
            "passwordHash": hashed_pwd,
            "balance": 50000
        }
        save_db(mock_db)
        
        flash(f"User '{username}' registered successfully with $5,000 starting balance!")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").lower().strip()
        password = request.form.get("password") or ""

        user = MOCK_USERS.get(username)
        if user and user["passwordHash"] == hash_password(password):
            otp = f"{secrets.randbelow(1000000):06d}"
            session["pending_user"] = username
            session["otp"] = otp
            session["otp_expires_at"] = time.time() + OTP_EXPIRY_SECONDS
            return redirect(url_for("verify_otp"))

        flash("Invalid username or password")
        return redirect(url_for("login"))

    return render_template("login.html")

@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    if "pending_user" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        user_otp = request.form.get("otp", "").strip()
        expires_at = session.get("otp_expires_at", 0)

        if time.time() > expires_at:
            session.pop("pending_user", None)
            session.pop("otp", None)
            session.pop("otp_expires_at", None)
            flash("OTP expired. Please login again.")
            return redirect(url_for("login"))

        if user_otp == session.get("otp"):
            session["logged_in_user"] = session["pending_user"]
            session.pop("pending_user", None)
            session.pop("otp", None)
            session.pop("otp_expires_at", None)
            return redirect(url_for("dashboard"))

        flash("Invalid OTP code")
            
    return render_template("otp.html", otp=session.get("otp"))

@app.route("/dashboard")
def dashboard():
    if "logged_in_user" not in session:
        return redirect(url_for("login"))
        
    username = session["logged_in_user"]
    balance = MOCK_USERS[username]["balance"]
            
    return render_template("dashboard.html", username=username, balance=balance)

@app.route("/transfer", methods=["POST"])
def transfer():
    if "logged_in_user" not in session:
        return redirect(url_for("login"))

    sender = session["logged_in_user"]
    receiver = request.form.get("receiver").lower()
    
    try:
        amount = int(request.form.get("amount"))
    except ValueError:
        flash("Invalid amount")
        return redirect(url_for("dashboard"))

    if amount <= 0:
        flash("Amount must be positive")
        return redirect(url_for("dashboard"))

    if receiver not in MOCK_USERS:
        flash("Transaction failed: Receiver does not exist.")
        return redirect(url_for("dashboard"))

    # --- FRAUD DETECTION LOGIC ---
    if amount > 10000:
        flash(f"🚨 FRAUD ALERT: Transfer blocked. Amount ({amount}) exceeds safe limit of 10,000.")
        return redirect(url_for("dashboard"))
        
    current_time = time.time()
    history = USER_TRANSFER_HISTORY.get(sender, [])
    recent_txs = [t for t in history if current_time - t < 60]
    
    if len(recent_txs) >= 2:
        flash("🚨 FRAUD ALERT: Transfer blocked. Too many transfers in a short time.")
        return redirect(url_for("dashboard"))

    if MOCK_USERS[sender]["balance"] < amount:
        flash("Insufficient funds")
        return redirect(url_for("dashboard"))

    # --- EXECUTE TRANSFER ON MOCK BLOCKCHAIN ---
    MOCK_USERS[sender]["balance"] -= amount
    MOCK_USERS[receiver]["balance"] += amount
    
    MOCK_TRANSACTIONS.append({
        "sender": sender,
        "receiver": receiver,
        "amount": amount,
        "timestamp": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(current_time))
    })
    save_db(mock_db)
    
    recent_txs.append(current_time)
    USER_TRANSFER_HISTORY[sender] = recent_txs
    
    flash(f"Success! ${amount} sent to {receiver}.")
    return redirect(url_for("dashboard"))

@app.route("/transactions")
def transactions():
    if "logged_in_user" not in session:
        return redirect(url_for("login"))

    username = session["logged_in_user"]
    return render_template("transaction.html", transactions=MOCK_TRANSACTIONS, username=username)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    print("--- RUNNING IN MOCK MODE (NO BLOCKCHAIN REQUIRED) ---")
    print("This version simulates the smart contract so you can see the website.")
    print("="*50 + "\n")
    app.run(debug=True, port=5000)
