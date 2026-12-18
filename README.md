# Class Sphere — Academic Timetable & Faculty Governance Portal

Class Sphere is a full-stack academic operations web application designed with a warm, light-themed interface for university department leadership. This repository implements the **Head of Department (HOD) Module**, enabling department heads to oversee faculty assignments, inspect academic cohorts, and publish version-controlled class/section timetables directly to matched instructors.

---

## HOD Module Description

The HOD Module acts as the authoritative department control center:
- **Secure Role-Gated Access**: Only authenticated accounts with the `hod` role can access HOD endpoints and pages. Passwords are hashed using **Argon2id**, sessions use **JWT** bearer tokens, and logout explicitly revokes active token IDs (`jti`) in PostgreSQL.
- **Live Department Overview**: Displays real-time PostgreSQL metrics for active faculty, configured classes and sections, timetable publication coverage, and recent audit activity.
- **Academic Structure & Faculty Directory**: Browse academic years, semesters, departments, classes, and sections, and search or filter faculty profiles along with their exact class/section teaching assignments.
- **Timetable Publishing & Version Control**: Upload JPG, JPEG, PNG, or PDF timetables with client + server validation (extension, MIME, magic-byte inspection, and 10 MB size cap), automatically detect distinct assigned teacher recipients, confirm details in a pre-publish dialog, store files safely, and preserve every historical revision.

---

## Feature List

- **Design System**: Bright beige, cream, warm gold, and muted orange HOD theme (`[data-theme="hod"]`) with CSS variables pre-prepared for future `[data-theme="teacher"]` and `[data-theme="student"]` themes.
- **Split-Screen Animated Login**: Class Sphere branding, email/password validation, show/hide password toggle, loading/error states, and a custom animated SVG classroom illustration featuring a teacher, students, and animated attendance/schedule cards.
- **HOD Dashboard (`/dashboard`)**: Welcome banner with department and active academic year, live stats cards, timetable publication progress bar, quick upload action, and live activity feed.
- **Faculty Directory (`/faculty`)**: Searchable and filterable faculty cards showing teacher IDs (`teacher_code`), designation, department, and class/section subject assignments.
- **Classes & Sections (`/classes`)**: Interactive hierarchy viewer for academic years, semesters, classes, and sections with click-to-inspect assigned instructors.
- **Timetable Management (`/timetables`)**:
  - Drag-and-drop + browse uploader for JPG, JPEG, PNG, and PDF files with instant preview, remove, and replace actions.
  - Academic assignment form (Academic Year, Semester, Department, Class, Section, optional notes) with cascading validation.
  - Automatic backend teacher recipient detection with duplicate elimination and empty-assignment warnings.
  - Confirmation dialog displaying academic summary and recipient count before publishing.
  - Atomic database transaction handling + duplicate checksum prevention.
  - Version history timeline identifying the latest version and allowing authenticated modal preview/download of current and archived versions.
- **Account Settings (`/settings`)**: Update HOD display name or rotate password securely.

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router v6, Axios, Lucide React
- **Backend**: Python 3.10+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2
- **Database**: PostgreSQL (tested with PostgreSQL 18 via `psycopg` 3)
- **Security**: Argon2id (`argon2-cffi`), JWT (`PyJWT`), server-side token revocation table

---

## Folder Structure

```text
class-sphere/
├── .env.example
├── .gitignore
├── README.md
├── run.txt
├── backend/
│   ├── .env.example
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   └── routes/
│   │   │       ├── academic.py
│   │   │       ├── auth.py
│   │   │       ├── dashboard.py
│   │   │       ├── faculty.py
│   │   │       └── timetables.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   └── security.py
│   │   ├── models/
│   │   │   ├── academic.py
│   │   │   ├── faculty.py
│   │   │   ├── timetable.py
│   │   │   └── user.py
│   │   ├── schemas/
│   │   │   ├── academic.py
│   │   │   ├── auth.py
│   │   │   ├── dashboard.py
│   │   │   ├── faculty.py
│   │   │   └── timetable.py
│   │   ├── scripts/
│   │   │   ├── init_hod.py
│   │   │   └── seed_academic.py
│   │   └── services/
│   │       ├── academic_service.py
│   │       ├── activity_service.py
│   │       ├── auth_service.py
│   │       ├── dashboard_service.py
│   │       ├── faculty_service.py
│   │       └── timetable_service.py
│   └── tests/
│       ├── conftest.py
│       └── test_hod_api.py
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── tsconfig.json
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── components/
        │   ├── common/
        │   ├── layout/
        │   ├── login/
        │   └── timetable/
        ├── hooks/
        ├── pages/
        ├── services/
        ├── styles/
        └── types/
```

---

## Prerequisites

- **Node.js** 18+ (tested on v24.14.0) and **npm**
- **Python** 3.10+ (tested on Python 3.10.11)
- **PostgreSQL** 14+ (tested on PostgreSQL 18) running locally on port `5432`
- **Git**

---

## Installation Instructions

1. **Clone or open the `class-sphere` repository**:
   ```powershell
   cd class-sphere
   ```

2. **Backend Setup**:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **Frontend Setup**:
   ```powershell
   cd ..\frontend
   npm install
   ```

---

## Environment Variable Instructions

Copy the example environment files before running migrations or starting servers:

- **Backend** (`backend/.env` from `backend/.env.example`):
  - `DATABASE_URL`: SQLAlchemy PostgreSQL URL, e.g. `postgresql+psycopg://postgres:postgres@localhost:5432/class_sphere`
  - `JWT_SECRET_KEY`: Long random secret key (32+ characters) used to sign JWT tokens
  - `JWT_ALGORITHM`: `HS256`
  - `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`: Token lifetime in minutes (default `480`)
  - `CORS_ORIGINS`: Comma-separated allowed frontend URLs (e.g. `http://localhost:5173,http://127.0.0.1:5173`)
  - `UPLOAD_DIR`: Local storage path for uploaded timetable files (default `uploads/timetables`)
  - `MAX_UPLOAD_SIZE_MB`: Maximum upload size in MB (default `10`)
  - `GEMINI_API_KEY`: Google Gemini API key (backend-only; never expose in frontend code)
  - `GEMINI_MODEL`: Primary multimodal extraction model (`gemini-3.1-flash-lite`)
  - `GEMINI_FALLBACK_MODEL`: Automatic fallback model on transient unavailability (`gemini-3.5-flash-lite`)
  - `GEMINI_TIMEOUT_SECONDS`: Timeout in seconds for Gemini API requests (default `25`)

- **Frontend** (`frontend/.env` from `frontend/.env.example`):
  - `VITE_API_BASE_URL`: Base URL for backend API (default `http://127.0.0.1:8000/api/v1`)
  - `VITE_APP_NAME`: Application display name (`Class Sphere`)

---

## PostgreSQL Setup

Ensure PostgreSQL is running on `localhost:5432`, then create the `class_sphere` database (if it does not exist):

```powershell
cd backend
.\.venv\Scripts\python.exe -c "import psycopg; conn = psycopg.connect('postgresql://postgres:postgres@localhost:5432/postgres', autocommit=True); cur = conn.cursor(); cur.execute('SELECT 1 FROM pg_database WHERE datname = %s', ('class_sphere',)); exists = cur.fetchone(); (not exists) and cur.execute('CREATE DATABASE class_sphere'); conn.close()"
```

---

## Database Migration Instructions

Run Alembic migrations from `class-sphere/backend`:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

Optionally seed sample academic years, semesters, departments, classes, sections, and faculty assignments:

```powershell
.\.venv\Scripts\python.exe -m app.scripts.seed_academic
```

---

## First HOD Account Setup

Use the secure CLI initializer (never hardcode production credentials in code):

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.scripts.init_hod
```

It interactively prompts for the HOD email, full name, and password (masked via `getpass`), hashes the password with **Argon2id**, and links the account to the specified department (`--department-code`, default `CSE`). You may also pass `--email`, `--name`, `--password`, and `--department-code` flags for scripted local setups.

---

## Backend Startup Instructions

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive OpenAPI/Swagger documentation is available at `http://127.0.0.1:8000/docs`.

---

## Frontend Startup Instructions

In a separate terminal:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## API Documentation

All endpoints are prefixed with `/api/v1`. Protected routes require `Authorization: Bearer <access_token>` for an active `hod` user.

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Public | Verify API & PostgreSQL database connectivity |
| `POST` | `/api/v1/auth/login` | Public | Authenticate HOD via Argon2id & issue JWT |
| `POST` | `/api/v1/auth/logout` | HOD | Revoke active JWT (`jti`) in PostgreSQL |
| `GET` | `/api/v1/auth/me` | HOD | Return authenticated HOD profile |
| `PATCH` | `/api/v1/auth/settings` | HOD | Update HOD display name or password |
| `GET` | `/api/v1/dashboard/overview` | HOD | Live faculty, class/section, status & activity metrics |
| `GET` | `/api/v1/academic/structure` | HOD | List departments, years, semesters, classes & sections |
| `GET` | `/api/v1/faculty` | HOD | List/search/filter faculty and their assignments |
| `GET` | `/api/v1/timetables/recipients` | HOD | Detect distinct assigned faculty for a class/section |
| `POST` | `/api/v1/timetables/extraction-jobs` | HOD | Queue async background Gemini extraction job and return `job_id` immediately |
| `GET` | `/api/v1/timetables/extraction-jobs/{job_id}` | HOD | Poll extraction job progress, failure category, or verified extraction result |
| `POST` | `/api/v1/timetables/extraction-jobs/{job_id}/cancel` | HOD | Cancel an in-flight extraction job |
| `POST` | `/api/v1/timetables/extract` | HOD | Synchronous Gemini extraction + deterministic validation endpoint |
| `POST` | `/api/v1/timetables/validate` | HOD | Deterministically re-validate HOD-edited schedule slots against PostgreSQL |
| `POST` | `/api/v1/timetables/publish` | HOD | Verify HOD-approved schedule, store file + slots + report & publish |
| `GET` | `/api/v1/timetables` | HOD | List published timetables and preserved version history |
| `GET` | `/api/v1/timetables/versions/{id}/file` | HOD | Authenticated file stream for timetable version preview/download |

---

## Known Limitations

- **Teacher & Student Portals**: Design tokens (`[data-theme="teacher"]`, `[data-theme="student"]`) and user role enums are prepared, while UI views in this release focus exclusively on the HOD module.
- **Notification Delivery**: Publishing records `TimetableRecipient` delivery entries in PostgreSQL rather than dispatching external SMTP emails or push notifications.
- **Local File Storage**: Timetable images and PDFs are stored on the local backend filesystem (`UPLOAD_DIR`); multi-instance production deployments should mount shared storage or integrate object storage (S3/GCS).
#   C l a s s - S p h e r e  
 