# Grid Frequency Volatility Analysis Web Application (Topic ID: GRD-03)

## Project Overview
- **Topic ID:** GRD-03 (Pillar 10: Smart Grid and Power Telemetry)
- **Course:** Computer Programming 1 — Final Project
- **Description:** A modular Flask web application extending Laboratory Activity 10 with authenticated researcher accounts, a reproducible NumPy/Pandas telemetry pipeline, statistical diagnostics, static visualizations, and playable Plotly animations.

## Dataset Information
- **Source & URL:** [Paste your Kaggle / Open Data URL here]
- **License:** [Paste dataset license, e.g., CC BY 4.0 / Open Data]
- **Variables & Units:** `timestamp` (UTC/Local datetime), `frequency_hz` (Hz), `load_mw` (MW), `period_group` (Peak vs. Off-Peak Hours)
- **Unique Subset Filter:** [Describe your exact filter rule, e.g., Site A / first 2,000 chronological observations]

## Features Retained from Activity 10 vs. New Extensions
- **Retained:** Flask app factory structure, SQLite + SQLAlchemy `User` model, Flask-WTF validation, CSRF protection, Werkzeug password hashing, Flask-Login session management, and shared Jinja2 base template.
- **New Extensions:** Animated Sign In, Sign Up (with password confirmation), and POST Sign Out pages; modular `analysis/pipeline.py` using NumPy (`ddof=1`); protected `/dashboard` and `/protected/...` routes; 3 static Matplotlib PNG charts; and 2 playable Plotly HTML animations.

## Setup & Local Execution Instructions
1. **Clone or extract the repository:**
   ```bash
   cd EDS_StudentNumber_Surname
   ```
2. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure the Secret Key (optional; a fallback placeholder is included for local testing):**
   ```bash
   set FLASK_SECRET_KEY=your-custom-secret-key
   ```
5. **Run the Flask application (automatically initializes an empty `instance/app.db`):**
   ```bash
   python app.py
   ```
6. Open `http://127.0.0` in your browser, click **Sign Up** to register a new account, **Sign In**, and click **Run / Refresh Analysis Pipeline** on the **Dashboard**.

## Known Limitations
- Linear Pearson correlation does not establish causal governor control response.
- IQR outlier flags identify statistical frequency excursions without utility fault logs to separate switching events from disturbances.
