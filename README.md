**Windows quick start** — Read START_HERE.txt and double-click start_windows.bat. This release adds SHA-256 checks for new evidence, a JSON manifest, atomic database commits for upload batches, cleanup on failed batches and stricter amount validation. The original release notes below describe prior versions.

# TRUSTNET AI — 3D Financial Fraud Intelligence Platform

**Prevent Before Fraud. Investigate After Fraud. Reveal the Pattern.**

TRUSTNET AI is a local hackathon prototype that connects preventive financial-identifier checks with post-incident evidence organisation through one shared SQLite intelligence database. The interface includes a dedicated 3D product landing page, a database-backed operations dashboard, and a Three.js relationship graph that users can orbit, zoom, search and inspect.

> **Important scope note:** This is an independent prototype. It is not connected to banks, payment networks, telecom providers, police, government databases or confidential intelligence feeds. Risk scores are explainable demo heuristics—not statistically validated fraud probabilities. A shared identifier does not establish identity, coordination or guilt.

## 1. What is included

### Visual experience
- Full-screen product landing page with an interactive 3D financial network globe.
- Three.js nodes, data routes, orbit rings, moving signal particles and mouse-responsive motion.
- Responsive dark navy / cyan / violet design with glass panels and restrained motion.
- 3D incident-to-identifier relationship graph with orbit, pan, zoom, node selection, search and type filtering.
- Reduced-motion handling and a CSS globe fallback if the Three.js CDN cannot be reached.

### Before Fraud
- UPI ID structure validation, normalisation and historical matching.
- QR image decoding and UPI URI extraction (payee ID, name, amount, currency and note where supplied).
- Phone-number checks against local records.
- URL structure inspection without visiting the supplied website.
- Explainable suspicious-message phrase analysis.

### After Fraud
- Incident registration with transaction details and user-provided description.
- Local account registration, password hashing, sign-in, sign-out and session-gated workspace access.
- Secure evidence file handling for PNG, JPG/JPEG, PDF, TXT and CSV.
- OCR/text extraction where supported; image OCR requires a local Tesseract installation.
- Candidate identifier extraction and historical matching.
- Source-labelled incident timeline and evidence index.
- Downloadable complaint-assistance PDF labelled for user review (not an official complaint or FIR).

### Shared engine
- One SQLite database using SQLAlchemy.
- Deduplicated normalised identifiers linked to multiple incidents.
- NetworkX graph data returned through the Flask API and rendered in 3D in the browser.
- Synthetic demo seed records and automated tests.

## 2. Windows installation — easiest method

**Recommended:** Windows 10/11, Python 3.13 (Python 3.12 is also supported), and VS Code.

1. Download `TRUSTNET_AI_Voice_100.zip`.
2. Extract it. The extracted folder should be named `TRUSTNET_AI_3D` and should directly contain `app.py`, `requirements.txt`, `.env.example` and `setup_windows.ps1`.
3. Open that exact `TRUSTNET_AI_3D` folder in VS Code.
4. In the VS Code PowerShell terminal, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_windows.ps1
```

The setup script checks the project files, creates `.venv` only when it does not already exist, installs dependencies, creates `.env`, seeds the synthetic demo data, and starts the Flask server. It does not try to recreate an existing virtual environment.

Open **http://127.0.0.1:5000** in Chrome. The root URL is the public 3D landing page. Select **Launch dashboard**, create your first local account, then sign in to open the workspace at `/dashboard`. You can also use `/register` and `/login` directly.

## 3. Manual installation (PowerShell)

Run from the folder containing `app.py` and `requirements.txt`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python seed_demo_data.py
python app.py
```

Do not run `python -m venv` again after the environment has already been created. Activate the existing environment or use `\.venv\Scripts\python.exe` directly.

## 4. If PowerShell says requirements.txt is missing

You are not in the extracted project root. Run:

```powershell
Get-Location
Get-ChildItem
```

The current folder must show `app.py`, `requirements.txt`, `config.py`, `.env.example` and `seed_demo_data.py`. If it does not, open the extracted `TRUSTNET_AI_3D` directory—not your old folder that may only contain `venv`.

## 5. Optional Tesseract OCR on Windows

Install Tesseract OCR from a trusted Windows distribution. Set the executable location in `.env`, for example:

```dotenv
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

Restart Flask after changing `.env`. TXT/CSV and embedded PDF text extraction do not require Tesseract. Scanned document/image OCR does.

## 6. Demo walkthrough

1. Open the landing page and interact with the 3D globe (move the pointer over it).
2. Select **Launch dashboard**.
3. Open **Before Fraud** and check the synthetic UPI ID `demo.collect@fictional`.
4. Try the fictional phone number `9000000001` or `https://pay-alert.example.com/verify`.
5. For QR scanning, upload a QR image containing a sample URI such as:
   `upi://pay?pa=demo.collect%40fictional&pn=Demo%20Payee&am=100.00&cu=INR&tn=Demo`
6. Open **After Fraud**, register a fictional incident and attach a sample screenshot, PDF, TXT or CSV.
7. Review candidate identifiers, evidence processing and the incident timeline.
8. Open **Fraud Intelligence Graph**. Drag to orbit, scroll to zoom, select a node, search identifiers or filter node types.
9. Download the complaint-assistance PDF from the incident details page.

All seeded incidents and identifiers are synthetic. Reserved example-domain URLs are used; the application does not contact those URLs.

## 7. Routes

| Route | Purpose |
|---|---|
| `/` | Public-facing 3D landing page |
| `/register` | Create a local workspace account |
| `/login` | Sign in to the workspace |
| `/logout` | Sign out (POST with CSRF token) |
| `/dashboard` | Database-backed workspace dashboard |
| `/before-fraud` | Preventive analysis tools |
| `/api/check-upi` | UPI historical check |
| `/api/scan-qr` | QR decoding and UPI extraction |
| `/api/check-phone` | Phone number historical check |
| `/api/check-url` | Non-network URL inspection |
| `/api/analyze-message` | Message indicator analysis |
| `/after-fraud` | Incident registration |
| `/api/incidents` | List/create incident API |
| `/incidents/<id>` | Incident details and evidence |
| `/api/incidents/<id>/evidence` | Evidence upload/processing |
| `/api/incidents/<id>/analyze` | Re-analyse incident |
| `/api/incidents/<id>/report` | Download PDF report |
| `/api/graph` | Interactive 3D graph page |
| `/api/graph/data` | Database graph data |
| `/history` | Incident history |
| `/about` | Platform details and limitations |

## 8. Tests

From the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests cover identifier normalisation/extraction, QR payload parsing, risk scoring, historical matching, incident creation, evidence handling, PDF generation, graph data and core routes.

## 9. Project structure

```text
TRUSTNET_AI_3D/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── README.md
├── setup_windows.ps1
├── start_windows.bat
├── seed_demo_data.py
├── database/             # SQLAlchemy models and DB extension
├── modules/              # QR, OCR, extraction, risk, matching, graph, PDF
├── routes/               # Flask blueprints, auth and APIs
├── templates/            # Landing, auth, dashboard, prevention, evidence, graph pages
├── static/css/            # Product landing and application styles
├── static/js/             # Three.js scenes and app interactions
├── uploads/               # Private local evidence storage
├── reports/               # Report output location
├── instance/              # SQLite database
└── tests/                 # unittest suite
```

## 10. Security boundaries and future production work

Prototype safeguards include SQLAlchemy parameterised operations, CSRF protection, upload size limits, extension and file-signature checks, random stored filenames, evidence files outside the public static folder, no automatic URL browsing, and no collection of banking secrets. This build is intended for a controlled local demonstration.

Before public/production use, add per-user record ownership/authorisation, email verification and password-reset flows, rate limits on login, encryption at rest and in transit, managed secrets, malware scanning and content sandboxing, rate limits, privacy/consent and retention workflows, immutable audit controls, backups, monitoring, threat modelling and independent security testing. Do not expose this prototype directly to the public internet.

## 11. Known limitations

- No live bank, payment network, telecom, government or police API integration.
- Registration/login and session gating are implemented, but the prototype is still a single shared workspace: incident records are not owned or segregated by account.
- QR results only decode available payload fields; they do not verify the payee.
- Message and URL analysis are rule-based and may produce false positives or miss threats.
- OCR output may be incomplete; unavailable Tesseract is reported rather than simulated.
- Audio/video evidence is not supported by this build.
- Graph links indicate shared data values only—not attribution or wrongdoing.
- The Three.js scenes are loaded from a CDN. If that CDN is unavailable, the landing page retains its CSS 3D-style globe fallback; the 3D relationship graph requires access to the Three.js modules.

## 12. Optional PaySim machine-learning model

TRUSTNET AI now includes a separate transaction-level LightGBM training pipeline for the Kaggle PaySim synthetic mobile-money dataset. See [`TRAIN_PAYSIM_GUIDE.md`](TRAIN_PAYSIM_GUIDE.md) for dataset placement, installation, training, evaluation and limitations.

Quick start (run from the project root after extracting the Kaggle CSV to `data/raw/paysim.csv`):

```powershell
python -m pip install -r requirements.txt
python -m ml.train_paysim --data ".\data\raw\paysim.csv"
python app.py
```

After training, sign in and open **Before Fraud → Transaction risk assessment**. The model checks transaction type, amount and simulation step. It is not a UPI-ID reputation model, does not use live banking data, and its score is not a calibrated probability. PaySim's Kaggle notes explain why post-transaction balance fields should be excluded; this pipeline also excludes account IDs and the existing `isFlaggedFraud` rule output to reduce leakage.

## 3D visual refresh (reference artwork)

This visual-only update adds a set of 12 image panels cropped from the TRUSTNET AI reference collage supplied by the project owner. The panels are stored in `static/images/scenes/` and are used as page-specific animated background artwork across the public landing page, sign-in/register pages, dashboard, Before Fraud, After Fraud, incident details, intelligence graph, incident history, About, and fallback pages.

The new `static/css/scene-3d.css` provides slowly drifting layered image planes, glass-like overlays, subtle light/grid effects, and responsive scene placement. `static/js/scene-motion.js` adds pointer parallax to the scene layers and subtle card tilt on desktop. Animation is disabled when the browser requests reduced motion. The landing page's existing interactive Three.js globe and the existing 3D relationship graph remain in place.

**Scope:** This refresh changes only frontend templates, CSS, JavaScript, and static image assets. Flask routes, database models, fraud-analysis modules, PaySim training/prediction code, evidence processing, uploads, and PDF generation are preserved unchanged from the prior PaySim-enabled archive.

## Evidence-first intake and voice guidance

On the After Fraud page, users can upload images, PDFs, text/CSV files, or videos for a temporary extraction preview before creating an incident. Image OCR requires Tesseract; video extraction samples up to 12 frames using OpenCV and OCRs visible text only (video audio is not transcribed). The preview endpoint deletes its temporary files and returns suggested form values; the user must review them. To attach evidence permanently, upload it again from the saved incident page. The incident evidence uploader accepts the same media types and stores evidence in the configured private upload directory.

The After Fraud and incident-detail pages include a question-driven voice assistant. See below for speech processing and limits.

OCR and video extraction are best-effort. Unsupported codecs, missing Tesseract, low-quality screenshots, or text not visible in sampled frames can result in incomplete extraction. All extracted values are suggestions and must be checked against original evidence.

## Voice assistant for India

On After Fraud, choose a topic or enter a question, then press Listen. Enable Read answers aloud for subsequent answers. To review an unsaved case, fill in the category and description and select Explain my case. Open a saved record for evidence signals and overlap counts. Refresh after attaching files. Use only fictional data on this shared demo.

The local Flask POST endpoint /api/case-guide receives the draft category, narrative and an amount-present flag or a saved case ID. It also receives the selected topic or reviewed question. Draft requests do not create cases. A scikit-learn TF-IDF nearest-example classifier routes English questions to eight topics. The answer uses fixed safety instructions and rule-based signals from the record. Similarity is not calibrated confidence. Short, ambiguous, negated or multi-part queries can be misunderstood. Use the topic buttons if the answer is off topic. No generative model or paid API key is needed.

Microphone use is optional. In a supported browser on localhost, select Use mic, grant permission, speak a general question, review it, then press Ask. Stop ends playback. Cancel mic ends dictation. Browser speech providers may process audio or spoken responses remotely. TRUSTNET does not store microphone audio. The assistant does not read back free text, raw evidence, identifiers or amounts. Use a private listening environment. If speech is unavailable, type questions and read the transcript.

Official references for the Indian reporting flow

- https://cybercrime.gov.in/
- https://www.rbi.org.in/scripts/FS_PressRelease.aspx?prid=53185
- https://www.rbi.org.in/scripts/Bs_viewcontent.aspx?Id=4922

For an urgent suspected fraudulent payment, contact the bank and call 1930 immediately. No action in this app files a report.

## 100-case edition

On a fresh installation the seed script creates 4 legacy examples and 96 additional incidents. The 24 fictional scenarios in data/scenarios.csv each have four variations covering a paused interaction, a debit check, a dispute and follow-up. Some synthetic identifiers repeat intentionally so the graph contains connected records. Amounts are illustrative. Dates are relative to seeding. The companion data/synthetic_cases.csv is a portable preview with phone fields omitted. The app uses seed_demo_data.py for database setup. Run that script again to add missing examples to an upgraded installation. Matching uses seeded status and title.

Play walkthrough reads the summary and actions at the selected speed. Similar example compares the description with a fixed catalogue using TF-IDF cosine similarity. The closest result must score at least 0.24 and beat the next by 0.05. These are heuristic thresholds. The comparison never searches other users' narratives. Voice recognition and playback depend on the browser. No real complaint is created. Use fictional data throughout.
