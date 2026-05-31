# MIRA — Medical Intelligence Robotic Automation

A health prediction application built with **Python (Flask)** backend, **SQLite** database, and a modern HTML/CSS/JS frontend. Uses the **Google Gemini AI API (free)** to generate intelligent health remarks from patient blood test results.

---

## Features

- **Full CRUD** — Create, Read, Update, Delete patient records
- **AI Health Remarks** — Automatic health risk analysis via Google Gemini AI on every record
- **Data Validation** — Email format, DOB (no future dates), numeric blood values
- **Persistent Storage** — SQLite database
- **Search** — Live search by name or email
- **Responsive UI** — Clean medical dashboard design

---

## Tech Stack

| Layer     | Technology                              |
|-----------|-----------------------------------------|
| Backend   | Python 3.10+, Flask                     |
| Database  | SQLite (via Python `sqlite3`)           |
| Frontend  | HTML5, CSS3, Vanilla JavaScript         |
| AI/ML API | Google Gemini 2.0 Flash (FREE tier)     |

---

## Getting Your FREE Gemini API Key

1. Go to **https://aistudio.google.com/app/apikey**
2. Sign in with your Google account
3. Click **"Create API key"**
4. Copy the key — that's it! No credit card, no billing setup needed.

**Free tier limits:** 1,500 requests/day, 1 million tokens/minute — more than enough.

---

## Setup & Run

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/mira-health.git
cd mira-health
```

### 2. Create a virtual environment
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set your FREE Gemini API key
```bash
cp .env.example .env

Or set it directly:
```bash
set GEMINI_API_KEY=AIza...         # Windows CMD
```

### 5. Run the application
```bash
python app.py
```

Open your browser at: **http://localhost:5000**

---

## API Endpoints

| Method | Endpoint              | Description          |
|--------|-----------------------|----------------------|
| GET    | `/api/patients`       | List all patients    |
| GET    | `/api/patients?q=...` | Search patients      |
| POST   | `/api/patients`       | Create patient       |
| GET    | `/api/patients/<id>`  | Get single patient   |
| PUT    | `/api/patients/<id>`  | Update patient       |
| DELETE | `/api/patients/<id>`  | Delete patient       |

---

## Patient Record Fields

| Field       | Type    | Validation                              |
|-------------|---------|------------------------------------------|
| full_name   | string  | Min 2 characters                        |
| dob         | date    | Cannot be today or future               |
| email       | string  | Valid email format, unique              |
| glucose     | float   | Non-negative numeric (mg/dL)            |
| haemoglobin | float   | Non-negative numeric (g/dL)             |
| cholesterol | float   | Non-negative numeric (mg/dL)            |
| remarks     | string  | AI-generated (auto-populated)           |

---

## Security Note

- **Never commit `.env` or `mira.db`** — excluded in `.gitignore`
- The `.env.example` shows required variables without real values
- All API keys must be set via environment variables only