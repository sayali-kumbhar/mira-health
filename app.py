from flask import Flask, request, jsonify, render_template
import sqlite3
import os
import re
import json
import urllib.request
from datetime import datetime, date

app = Flask(__name__)
DB_PATH = "mira.db"

# ── Database Setup ──────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name   TEXT    NOT NULL,
                dob         TEXT    NOT NULL,
                email       TEXT    NOT NULL UNIQUE,
                glucose     REAL    NOT NULL,
                haemoglobin REAL    NOT NULL,
                cholesterol REAL    NOT NULL,
                remarks     TEXT,
                created_at  TEXT    DEFAULT (datetime('now'))
            )
        """)
        conn.commit()

init_db()

# ── Validation Helpers ──────────────────────────────────────────────────────────

def validate_patient(data, update=False):
    errors = []

    if not update or "full_name" in data:
        name = data.get("full_name", "").strip()
        if not name or len(name) < 2:
            errors.append("Full name must be at least 2 characters.")

    if not update or "dob" in data:
        dob_str = data.get("dob", "")
        try:
            dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
            if dob >= date.today():
                errors.append("Date of birth cannot be today or a future date.")
        except ValueError:
            errors.append("Date of birth must be in YYYY-MM-DD format.")

    if not update or "email" in data:
        email = data.get("email", "").strip()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors.append("Invalid email address format.")

    for field in ["glucose", "haemoglobin", "cholesterol"]:
        if not update or field in data:
            val = data.get(field)
            try:
                fval = float(val)
                if fval < 0:
                    errors.append(f"{field.capitalize()} must be a non-negative number.")
            except (TypeError, ValueError):
                errors.append(f"{field.capitalize()} must be a numeric value.")

    return errors

# ── Rule-Based Fallback Assessment ─────────────────────────────────────────────

def rule_based_remarks(glucose, haemoglobin, cholesterol):
    """
    Local rule-based health assessment — used when Gemini API is unavailable
    or rate-limited. No API call needed; runs instantly offline.
    """
    issues  = []
    positives = []

    # Glucose evaluation
    g = float(glucose)
    if g > 126:
        issues.append("glucose is significantly elevated, suggesting possible diabetes risk")
    elif g > 99:
        issues.append("glucose is slightly above normal (pre-diabetic range)")
    elif g < 70:
        issues.append("glucose is below normal, indicating possible hypoglycaemia")
    else:
        positives.append("glucose is within the healthy fasting range")

    # Haemoglobin evaluation
    h = float(haemoglobin)
    if h < 12:
        issues.append("haemoglobin is low, indicating possible anaemia")
    elif h > 17.5:
        issues.append("haemoglobin is elevated, which may warrant further evaluation")
    else:
        positives.append("haemoglobin is within normal limits")

    # Cholesterol evaluation
    c = float(cholesterol)
    if c >= 240:
        issues.append("cholesterol is high, posing a potential cardiovascular risk")
    elif c >= 200:
        issues.append("cholesterol is borderline high and should be monitored")
    else:
        positives.append("cholesterol is at a desirable level")

    # Build remark
    parts = []
    if issues:
        parts.append("The results indicate that " + "; and ".join(issues) + ".")
    if positives:
        parts.append("On a positive note, " + " and ".join(positives) + ".")
    if issues:
        parts.append("It is advisable to consult a healthcare professional for a detailed evaluation.")
    else:
        parts.append("Overall, the blood test values appear healthy. Maintain a balanced diet and regular check-ups.")

    return " ".join(parts)


# ── AI Remarks via Google Gemini (FREE) with fallback ──────────────────────────

def generate_ai_remarks(full_name, dob, glucose, haemoglobin, cholesterol):
    """
    Calls Google Gemini API (free tier) to generate health remarks.
    Falls back to a local rule-based assessment if:
      - API key is not set
      - Rate limit (429) is hit
      - Any network/API error occurs
    Free API key: https://aistudio.google.com/app/apikey
    Free limit: 15 requests/min, 1,500 requests/day.
    """
    api_key = os.environ.get("GEMINI_API_KEY")

    # ── Try Gemini first ──────────────────────────────────────────────────────
    if api_key:
        try:
            birth_date = datetime.strptime(dob, "%Y-%m-%d").date()
            age = (date.today() - birth_date).days // 365
        except Exception:
            age = "unknown"

        prompt = (
            "You are a medical AI assistant. Based on the following blood test results, "
            "provide a concise health assessment in 2-3 sentences. Mention possible health risks "
            "or positive indicators. Do NOT provide a diagnosis — only an informational risk summary.\n\n"
            f"Patient: {full_name}, Age: {age}\n"
            f"Blood Test Results:\n"
            f"- Glucose: {glucose} mg/dL  (normal fasting: 70-99 mg/dL)\n"
            f"- Haemoglobin: {haemoglobin} g/dL  (normal: 12-17.5 g/dL)\n"
            f"- Cholesterol: {cholesterol} mg/dL  (desirable: <200 mg/dL)\n\n"
            "Provide a brief, friendly health remark in 2-3 sentences."
        )

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.0-flash:generateContent?key={api_key}"
        )
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": 200, "temperature": 0.4}
        }).encode("utf-8")

        try:
            req = urllib.request.Request(
                url, data=payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            return result["candidates"][0]["content"]["parts"][0]["text"].strip()

        except urllib.error.HTTPError as e:
            # 429 = rate limited, 403 = quota exceeded — use local fallback
            if e.code in (429, 403):
                return rule_based_remarks(glucose, haemoglobin, cholesterol)
            return rule_based_remarks(glucose, haemoglobin, cholesterol)

        except Exception:
            # Any other error (timeout, network, parse) — use local fallback
            return rule_based_remarks(glucose, haemoglobin, cholesterol)

    # ── No API key set — use local fallback ──────────────────────────────────
    return rule_based_remarks(glucose, haemoglobin, cholesterol)

# ── Routes ──────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")

# CREATE
@app.route("/api/patients", methods=["POST"])
def create_patient():
    data = request.get_json()
    errors = validate_patient(data)
    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    remarks = generate_ai_remarks(
        data["full_name"], data["dob"],
        data["glucose"], data["haemoglobin"], data["cholesterol"]
    )

    try:
        with get_db() as conn:
            cur = conn.execute(
                """INSERT INTO patients (full_name, dob, email, glucose, haemoglobin, cholesterol, remarks)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (data["full_name"].strip(), data["dob"], data["email"].strip().lower(),
                 float(data["glucose"]), float(data["haemoglobin"]),
                 float(data["cholesterol"]), remarks)
            )
            conn.commit()
            pid = cur.lastrowid
        patient = dict(get_db().execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone())
        return jsonify({"success": True, "patient": patient}), 201
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "errors": ["Email address already exists."]}), 400

# READ ALL
@app.route("/api/patients", methods=["GET"])
def get_patients():
    search = request.args.get("q", "").strip()
    with get_db() as conn:
        if search:
            rows = conn.execute(
                "SELECT * FROM patients WHERE full_name LIKE ? OR email LIKE ? ORDER BY id DESC",
                (f"%{search}%", f"%{search}%")
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM patients ORDER BY id DESC").fetchall()
    return jsonify({"success": True, "patients": [dict(r) for r in rows]})

# READ ONE
@app.route("/api/patients/<int:pid>", methods=["GET"])
def get_patient(pid):
    row = get_db().execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone()
    if not row:
        return jsonify({"success": False, "errors": ["Patient not found."]}), 404
    return jsonify({"success": True, "patient": dict(row)})

# UPDATE
@app.route("/api/patients/<int:pid>", methods=["PUT"])
def update_patient(pid):
    data = request.get_json()
    errors = validate_patient(data, update=True)
    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    row = get_db().execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone()
    if not row:
        return jsonify({"success": False, "errors": ["Patient not found."]}), 404

    existing = dict(row)
    full_name   = data.get("full_name",   existing["full_name"]).strip()
    dob         = data.get("dob",         existing["dob"])
    email       = data.get("email",       existing["email"]).strip().lower()
    glucose     = float(data.get("glucose",     existing["glucose"]))
    haemoglobin = float(data.get("haemoglobin", existing["haemoglobin"]))
    cholesterol = float(data.get("cholesterol", existing["cholesterol"]))

    # Regenerate AI remarks if blood values changed
    values_changed = any([
        str(glucose)     != str(existing["glucose"]),
        str(haemoglobin) != str(existing["haemoglobin"]),
        str(cholesterol) != str(existing["cholesterol"]),
    ])
    remarks = generate_ai_remarks(full_name, dob, glucose, haemoglobin, cholesterol) \
              if values_changed else existing["remarks"]

    try:
        with get_db() as conn:
            conn.execute(
                """UPDATE patients SET full_name=?, dob=?, email=?, glucose=?,
                   haemoglobin=?, cholesterol=?, remarks=? WHERE id=?""",
                (full_name, dob, email, glucose, haemoglobin, cholesterol, remarks, pid)
            )
            conn.commit()
        patient = dict(get_db().execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone())
        return jsonify({"success": True, "patient": patient})
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "errors": ["Email address already exists."]}), 400

# DELETE
@app.route("/api/patients/<int:pid>", methods=["DELETE"])
def delete_patient(pid):
    row = get_db().execute("SELECT id FROM patients WHERE id=?", (pid,)).fetchone()
    if not row:
        return jsonify({"success": False, "errors": ["Patient not found."]}), 404
    with get_db() as conn:
        conn.execute("DELETE FROM patients WHERE id=?", (pid,))
        conn.commit()
    return jsonify({"success": True, "message": "Patient deleted successfully."})

if __name__ == "__main__":
    app.run(debug=True, port=5000)