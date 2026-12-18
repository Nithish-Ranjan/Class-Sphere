# Class Sphere

**Smart Classroom Management, Attendance Monitoring and Campus Safety Platform**

Class Sphere is a web-based academic management platform designed to support institutional administration, faculty workflows, student services, classroom attendance monitoring, activity insights, and campus safety.

The platform provides separate portals for Students, Faculty, Heads of Department (HOD), and Administrators. It uses a centralized backend, PostgreSQL database, role-based authentication, and a responsive web interface.

---

## Table of Contents

1. Project Overview
2. Key Features
3. User Roles
4. Technology Stack
5. System Architecture
6. Project Structure
7. Prerequisites
8. Installation and Setup
9. Database Configuration
10. Environment Variables
11. Running the Application
12. Database Migrations
13. Face Recognition and Attendance
14. API Documentation
15. Testing
16. Troubleshooting
17. Security and Data Privacy
18. Future Enhancements
19. License and Acknowledgements

---

## 1. Project Overview

Class Sphere aims to simplify academic and classroom management through a centralized digital platform.

Traditional classroom management often involves disconnected systems for attendance, academic information, faculty coordination, student monitoring, and incident reporting.

Class Sphere brings these workflows together through dedicated portals and a shared database.

### Main Objectives

- Simplify academic administration.
- Provide faculty with centralized classroom management tools.
- Allow students to access their academic information.
- Support classroom attendance workflows.
- Provide classroom activity insights.
- Improve communication and notification management.
- Support campus safety and emergency reporting.
- Maintain secure access through role-based authentication.

---

## 2. Key Features

### 2.1 HOD Portal

The HOD portal provides department-level management and monitoring.

Features include:

- Department dashboard.
- Student overview.
- Faculty overview.
- Class and section management.
- Faculty assignment management.
- Timetable management.
- Timetable validation and publishing.
- Attendance dispute review.
- Classroom activity overview.
- SOS and safety incident monitoring.
- Audit and administrative activity review.

### 2.2 Faculty Portal

The Faculty portal provides tools for managing classroom activities.

Features include:

- Faculty dashboard.
- Assigned classes and timetable.
- Classroom attendance sessions.
- Student attendance review.
- Manual attendance corrections.
- Classroom face detection workflow.
- Attendance session finalization.
- Class Log.
- Classroom activity information.
- Notifications.
- Safety incident management.

### 2.3 Student Portal

The Student portal provides access to academic and personal classroom information.

Features include:

- Student dashboard.
- Student profile.
- Class timetable.
- Attendance history.
- Subject-wise attendance.
- Classroom activity history.
- Activity comparison.
- Attendance dispute submission.
- Notifications.
- Emergency SOS.
- Optional face registration.

### 2.4 Administrator Portal

The Administrator portal provides institution-level management.

Features include:

- Institution dashboard.
- Department management.
- User management.
- Role management.
- Academic batch management.
- Section management.
- Subject management.
- Student and faculty profile provisioning.
- Administrative audit review.

### 2.5 Attendance Management

Class Sphere supports attendance workflows involving:

- Faculty-controlled attendance sessions.
- Student attendance rosters.
- Manual attendance review.
- Attendance corrections.
- Face detection and identification workflows.
- Uncertain identification handling.
- Attendance finalization.
- Attendance dispute management.

### 2.6 Classroom Activity Monitoring

The platform provides classroom activity information and comparison features.

Supported activity information depends on the activity functionality implemented and configured in the project.

Activity records and analytics should be distinguished from actual CCTV or AI observations when demonstration data is used.

### 2.7 Campus Safety

Safety-related functionality includes:

- Emergency SOS reporting.
- Incident tracking.
- Incident acknowledgement.
- Incident escalation.
- Incident resolution.
- Incident history.

---

## 3. User Roles

| Role | Portal | Main Responsibility |
|---|---|---|
| STUDENT | Student Portal | View academic information and classroom activity |
| FACULTY | Faculty Portal | Manage classes and attendance |
| HOD | HOD Portal | Manage department operations |
| ADMIN | Administrator Portal | Manage institution and academic structure |

Each role has access to its permitted modules through role-based authentication and authorization.

---

## 4. Technology Stack

### Frontend

- React 18
- TypeScript
- Vite 5
- Tailwind CSS
- React Router
- Axios
- Lucide React

### Backend

- Python 3.12+
- FastAPI
- SQLAlchemy 2.0
- Pydantic
- Uvicorn
- Alembic
- Argon2 password hashing
- JWT authentication

### Database

- PostgreSQL 14+
- PostgreSQL Row-Level Security
- UUID support
- Database migrations through Alembic

### Face Processing

- OpenCV
- ONNX Runtime
- NumPy
- YOLO-based face detection
- ArcFace-based face embeddings

The face-processing features require their configured model assets and appropriate security settings.

### Development Tools

- Visual Studio Code
- Antigravity
- Git
- Node.js
- Python
- PostgreSQL
- Docker (optional)

---

## 5. System Architecture

Class Sphere follows a frontend-backend-database architecture.

```text
                 CLASSSPHERE
                      |
          +-----------+-----------+
          |           |           |
       STUDENT      FACULTY       HOD
       PORTAL       PORTAL       PORTAL
          |           |           |
          +-----------+-----------+
                      |
                ADMIN PORTAL
                      |
                      |
              REACT FRONTEND
                      |
                 AXIOS API
                      |
                      |
               FASTAPI BACKEND
                      |
        +-------------+-------------+
        |             |             |
    AUTHENTICATION  SERVICES     API ROUTES
        |             |             |
        +-------------+-------------+
                      |
                SQLALCHEMY
                      |
                 POSTGRESQL
                      |
             DATABASE STORAGE
```

### Application Flow

1. The user opens the Class Sphere web application.
2. The user logs in using their credentials.
3. The backend validates the credentials.
4. The backend issues authentication tokens.
5. The frontend identifies the user's authorized role.
6. The user is redirected to the corresponding portal.
7. Portal operations communicate with the backend through REST APIs.
8. The backend validates authorization and processes requests.
9. Data is stored or retrieved from PostgreSQL.

---

## 6. Project Structure

The repository is organized into separate frontend, backend, documentation, and MCP server directories.

```text
Class-Sphere-main/
│
├── README.md
│
├── .gitignore
│
├── classesphere-backend/
│   │
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── endpoints/
│   │   │       │   ├── admin.py
│   │   │       │   ├── auth.py
│   │   │       │   ├── face_registration.py
│   │   │       │   ├── faculty.py
│   │   │       │   ├── health.py
│   │   │       │   ├── hod.py
│   │   │       │   ├── incidents.py
│   │   │       │   ├── notifications.py
│   │   │       │   ├── students.py
│   │   │       │   └── test_roles.py
│   │   │       │
│   │   │       └── router.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── dependencies.py
│   │   │   ├── exceptions.py
│   │   │   ├── logging.py
│   │   │   ├── permissions.py
│   │   │   └── security.py
│   │   │
│   │   ├── models/
│   │   │   ├── biometrics.py
│   │   │   ├── cohorts.py
│   │   │   ├── curriculum.py
│   │   │   ├── governance.py
│   │   │   ├── identity.py
│   │   │   ├── infrastructure.py
│   │   │   ├── operations.py
│   │   │   ├── safety.py
│   │   │   ├── telemetry.py
│   │   │   ├── tenancy.py
│   │   │   └── timetable.py
│   │   │
│   │   ├── schemas/
│   │   │
│   │   └── services/
│   │       ├── auth_service.py
│   │       ├── biometric_crypto.py
│   │       ├── biometric_pipeline.py
│   │       ├── classroom_identification_service.py
│   │       ├── face_registration_service.py
│   │       ├── student_service.py
│   │       ├── timetable_service.py
│   │       └── yolo_face_detector.py
│   │
│   ├── alembic/
│   │   └── versions/
│   │
│   ├── scripts/
│   │   ├── init_db_roles.py
│   │   ├── audit_database.py
│   │   ├── inspect_db.py
│   │   ├── calibrate_biometric_thresholds.py
│   │   └── setup_pg16.py
│   │
│   ├── tests/
│   │
│   ├── .env.example
│   ├── alembic.ini
│   ├── docker-compose.yml
│   ├── pytest.ini
│   └── requirements.txt
│
├── frontend/
│   │
│   ├── public/
│   │
│   ├── src/
│   │   ├── components/
│   │   │   ├── Layout/
│   │   │   ├── attendance/
│   │   │   ├── camera/
│   │   │   ├── faculty/
│   │   │   └── ui/
│   │   │
│   │   ├── context/
│   │   │   ├── AuthContext.tsx
│   │   │   └── NavContext.tsx
│   │   │
│   │   ├── hooks/
│   │   ├── pages/
│   │   │   ├── Admin/
│   │   │   ├── Auth/
│   │   │   ├── Faculty/
│   │   │   ├── HOD/
│   │   │   ├── Shared/
│   │   │   └── Student/
│   │   │
│   │   ├── services/
│   │   │   └── api.ts
│   │   │
│   │   ├── tokens/
│   │   ├── types/
│   │   ├── utils/
│   │   ├── App.tsx
│   │   ├── index.css
│   │   └── main.tsx
│   │
│   ├── index.html
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── mcp-server/
│   ├── src/
│   │   ├── tools/
│   │   ├── api.ts
│   │   ├── constants.ts
│   │   ├── format.ts
│   │   └── index.ts
│   ├── scripts/
│   ├── package.json
│   └── README.md
│
└── docs/
    └── INTEGRATION.md
```

**Note:** The tree highlights the main source directories and files. It is not an exhaustive listing of every file.

---

## 7. Prerequisites

Install the following before running the application.

| Software | Required Version |
|---|---|
| Python | 3.12 or later |
| Node.js | 20.3 or later |
| PostgreSQL | 14 or later |
| pnpm | Recommended |
| Git | Latest stable |
| Docker | Optional |

### Verify installations

```bash
python --version
node --version
npm --version
pnpm --version
psql --version
```

If pnpm is not installed:

```bash
npm install -g pnpm
```

---

## 8. Installation and Setup

### Step 1: Download or Clone the Project

If using Git:

```bash
git clone YOUR_REPOSITORY_URL
```

Move into the project directory:

```bash
cd Class-Sphere-main
```

If using the downloaded ZIP, extract it and open the extracted `Class-Sphere-main` folder.

### Step 2: Configure the Backend Environment

Open the backend directory:

```bash
cd classesphere-backend
```

Create a Python virtual environment:

```bash
python -m venv .venv
```

Activate it.

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

**Windows Command Prompt:**

```cmd
.venv\Scripts\activate.bat
```

**Linux/macOS:**

```bash
source .venv/bin/activate
```

Install backend dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables

Copy the example environment file.

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
```

**Linux/macOS:**

```bash
cp .env.example .env
```

Open `.env` and configure the database connection and credentials.

Do not commit `.env` to Git.

---

## 9. Database Configuration

Class Sphere uses PostgreSQL as its primary database.

### Option A: Run PostgreSQL Using Docker

Open a terminal inside `classsphere-backend`.

Start PostgreSQL:

```bash
docker compose up -d db
```

Check the container:

```bash
docker ps
```

View database logs:

```bash
docker compose logs db
```

Stop the database:

```bash
docker compose down
```

The Docker Compose file uses port `5432` by default.

If your `.env` uses port `5433`, set `POSTGRES_PORT=5433` before starting Docker Compose so the host port and application configuration match.

### Option B: Use a Local PostgreSQL Installation

1. Install PostgreSQL.
2. Start the PostgreSQL service.
3. Create a database named `classsphere`.
4. Configure the database credentials in `.env`.
5. Ensure the PostgreSQL extensions required by the migrations can be installed.

### Database Roles

The project separates database privileges:

- `classsphere_migrator`: used for schema migrations.
- `classsphere_app`: used by the application at runtime.

The repository includes database role initialization scripts:

```bash
python scripts/init_db_roles.py
```

Run this only after configuring a PostgreSQL administrator connection in `.env`. If Docker's initialization SQL has already created the roles, verify the setup instead of blindly recreating them.

### Database Connection Variables

Example development configuration:

```env
POSTGRES_SERVER=127.0.0.1
POSTGRES_PORT=5433
POSTGRES_DB=classsphere
POSTGRES_USER=postgres
POSTGRES_PASSWORD=YOUR_LOCAL_DATABASE_PASSWORD
```

Ensure the database URLs use the same host, port and database:

```env
DATABASE_URL=postgresql+asyncpg://classsphere_app:YOUR_APP_PASSWORD@127.0.0.1:5433/classsphere

MIGRATION_DATABASE_URL=postgresql+psycopg://classsphere_migrator:YOUR_MIGRATOR_PASSWORD@127.0.0.1:5433/classsphere

ADMIN_DATABASE_URL=postgresql+psycopg://postgres:YOUR_LOCAL_DATABASE_PASSWORD@127.0.0.1:5433/classsphere
```

Use your actual configured passwords.

---

## 10. Environment Variables

The backend reads configuration from:

`classsphere-backend/.env`

Important configuration categories include:

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | Application environment |
| `LOG_LEVEL` | Logging level |
| `POSTGRES_SERVER` | Database host |
| `POSTGRES_PORT` | Database port |
| `POSTGRES_DB` | Database name |
| `POSTGRES_USER` | Database administrator username |
| `POSTGRES_PASSWORD` | Database administrator password |
| `DATABASE_URL` | Application database connection |
| `MIGRATION_DATABASE_URL` | Migration database connection |
| `ADMIN_DATABASE_URL` | Administrative database connection |
| `JWT_ALGORITHM` | JWT signing algorithm |
| `JWT_PRIVATE_KEY_PATH` | Private signing key path |
| `JWT_PUBLIC_KEY_PATH` | Public verification key path |
| `CORS_ORIGINS` | Allowed frontend origins |
| `BIOMETRIC_ENCRYPTION_KEY` | Biometric data encryption key |
| `ARCFACE_MODEL_PATH` | ArcFace ONNX model path |
| `YOLO_FACE_MODEL_PATH` | YOLO face detection model path |
| `BIOMETRIC_IDENTIFICATION_ENABLED` | Controls face identification |
| `BIOMETRIC_THRESHOLDS_CALIBRATED` | Indicates whether matching thresholds have been calibrated |

The actual settings and defaults are defined in:

`classsphere-backend/app/core/config.py`

### Security Warning

The example environment file contains development-oriented credentials.

Before production deployment:
- Replace all default passwords.
- Configure strong database credentials.
- Configure persistent JWT signing keys.
- Configure a secure biometric encryption key.
- Restrict CORS origins.
- Never expose secret keys in frontend code.
- Never upload `.env` or private keys to Git.

---

## 11. Database Migrations

Class Sphere uses Alembic to manage database schema changes.

After configuring PostgreSQL and the environment variables, run:

```bash
cd classesphere-backend
alembic upgrade head
```

This applies all available migrations.

### Check Migration Status

```bash
alembic current
```

### View Migration History

```bash
alembic history
```

### Generate a New Migration

Only when a schema change is intentionally implemented:

```bash
alembic revision --autogenerate -m "describe_schema_change"
```

Review the generated migration before applying it.

### Apply the New Migration

```bash
alembic upgrade head
```

Do not manually delete or recreate database tables to resolve migration problems.

---

## 12. Running the Application

The backend and frontend must run separately during local development.

### Terminal 1: Start the Backend

Open a terminal:

```bash
cd classesphere-backend
```

Activate the virtual environment.

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Start FastAPI:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend address:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

Health endpoints:

```text
http://127.0.0.1:8000/api/v1/health/live
http://127.0.0.1:8000/api/v1/health/ready
```

### Terminal 2: Start the Frontend

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
pnpm install
```

If using npm instead:

```bash
npm install
```

Start the Vite development server:

```bash
pnpm dev
```

Or:

```bash
npm run dev
```

Frontend address:

```text
http://127.0.0.1:5173
```

The Vite configuration proxies `/api/v1` requests to the backend at `http://127.0.0.1:8000`.

### Important

Keep both terminals running while using the application.

The PostgreSQL database must also be running.

---

## 13. Face Recognition and Attendance

Class Sphere includes a staged biometric workflow.

### Face Registration

The face-registration workflow supports student face enrollment and protected storage of biometric representations.

### Face Detection

The classroom face-detection workflow uses the configured YOLO face detector to locate faces in classroom images.

### Face Identification

The identification pipeline uses ArcFace embeddings to compare detected faces against enrolled references.

### Important Configuration

Face processing depends on model files being available at the configured locations.

The configuration defines:

```env
BIOMETRIC_MODEL_DIR=.models
ARCFACE_MODEL_PATH=.models/w600k_r50.onnx
YOLO_FACE_MODEL_PATH=.models/yolov8n-face-lindevs.onnx
```

The model files are not included in the uploaded project ZIP.

Do not assume face detection or identification is ready until the required compatible model files are supplied and the configured paths are verified.

### Identification Safety

The repository includes safeguards for uncertain identification.

The following settings are disabled by default:

```env
BIOMETRIC_IDENTIFICATION_ENABLED=false
BIOMETRIC_THRESHOLDS_CALIBRATED=false
```

Do not enable automatic identification without validating the model pipeline and calibrating the matching thresholds using appropriate validation data.

A similarity score must not be interpreted as a guaranteed probability of identity.

Faculty review and attendance verification safeguards must be preserved.

---

## 14. API Documentation

Class Sphere provides REST APIs through FastAPI.

Base API path:

```text
/api/v1
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### Main API Groups

| API Group | Purpose |
|---|---|
| `/api/v1/auth` | Authentication and user sessions |
| `/api/v1/students` | Student operations |
| `/api/v1/faculty` | Faculty operations |
| `/api/v1/hod` | HOD and department operations |
| `/api/v1/admin` | Institution administration |
| `/api/v1/incidents` | Safety and SOS incident management |
| `/api/v1/notifications` | Notification operations |
| `/api/v1/health` | Application health checks |

### Authentication Endpoints

```text
POST /api/v1/auth/login
POST /api/v1/auth/refresh
POST /api/v1/auth/logout
GET  /api/v1/auth/me
```

### Student Endpoints

```text
GET  /api/v1/students/dashboard
GET  /api/v1/students/profile
GET  /api/v1/students/class-companion
GET  /api/v1/students/attendance/history
GET  /api/v1/students/attendance/subject-wise
GET  /api/v1/students/activity
GET  /api/v1/students/activity/comparison
POST /api/v1/students/sos
GET  /api/v1/students/notifications
```

### Faculty Endpoints

```text
GET  /api/v1/faculty/dashboard
GET  /api/v1/faculty/timetable
GET  /api/v1/faculty/today-classes
POST /api/v1/faculty/attendance/start
GET  /api/v1/faculty/attendance/{session_id}
POST /api/v1/faculty/attendance/{session_id}/finalize
POST /api/v1/faculty/face-detection
```

### HOD Endpoints

```text
GET  /api/v1/hod/dashboard
GET  /api/v1/hod/student-overview
GET  /api/v1/hod/faculty-overview
GET  /api/v1/hod/class-overview
GET  /api/v1/hod/timetable
GET  /api/v1/hod/timetable/workspace
```

### Administrator Endpoints

```text
GET  /api/v1/admin/dashboard
GET  /api/v1/admin/departments
GET  /api/v1/admin/users
GET  /api/v1/admin/academics/batches
GET  /api/v1/admin/academics/sections
GET  /api/v1/admin/academics/subjects
GET  /api/v1/admin/audit/events
```

For request parameters, response schemas, and additional endpoints, refer to the interactive API documentation.

---

## 15. Testing

The backend includes a pytest test suite.

### Run Backend Tests

From the backend directory:

```bash
pytest -v
```

For a concise summary:

```bash
pytest -q
```

### Run a Specific Test

```bash
pytest tests/test_01_schema_and_extensions.py -v
```

### Frontend TypeScript Check

From the frontend directory:

```bash
pnpm typecheck
```

Or:

```bash
npm run typecheck
```

### Frontend Production Build

```bash
pnpm build
```

Or:

```bash
npm run build
```

The build performs the configured TypeScript check before generating the production frontend.

### Test Categories

The repository includes tests covering:

- Database schema and extensions.
- Timetable conflicts.
- Multi-tenant database security.
- Demo fixture immutability.
- Attendance disputes.
- Idempotency.
- SOS lifecycle.
- Audit ledger integrity.
- Authentication.
- Password security.
- Role authorization.
- Student operations.
- Face registration.
- Face detection.
- Classroom face identification.
- HOD timetable management.
- Administrator operations.
- Attendance finalization.

Run tests against an isolated test database. Some integration tests create or remove test institution data. Do not run destructive test suites against a database containing important manual or production records.

---

## 16. Troubleshooting

### Problem 1: Backend Cannot Connect to PostgreSQL

Possible causes:
- PostgreSQL is not running.
- Incorrect database port.
- Incorrect username or password.
- Incorrect database URL.

Solutions:

```bash
docker ps
```

Check the `.env` database configuration.

Ensure the PostgreSQL host and port match the Docker or local PostgreSQL configuration.

### Problem 2: Frontend Cannot Reach Backend

Check that the backend is running:

```text
http://127.0.0.1:8000
```

Check that the frontend uses the configured Vite proxy.

Restart both frontend and backend after changing configuration.

### Problem 3: Database Migration Failure

Check:

```bash
alembic current
alembic history
```

Verify that the migration database URL points to the correct PostgreSQL instance and that the migration role has the required privileges.

### Problem 4: Python Dependency Errors

Activate the virtual environment and reinstall dependencies:

```bash
pip install -r requirements.txt
```

Use the supported Python version.

### Problem 5: Node Dependency Errors

From the frontend directory:

```bash
pnpm install
```

If using npm:

```bash
npm install
```

### Problem 6: Face Recognition Is Not Working

Check:

- Required model files are available.
- Configured model paths are correct.
- ONNX Runtime is installed.
- Biometric encryption is configured.
- Identification feature flags are set appropriately.
- Matching thresholds have been calibrated.

Do not enable identification simply to bypass a model or configuration error.

### Problem 7: Port Already in Use

If port `8000` is occupied, select another backend port and update the Vite proxy accordingly.

If port `5173` is occupied, configure another Vite development port.

Keep the frontend API proxy target consistent with the backend address.

---

## 17. Security and Data Privacy

Class Sphere uses security controls intended to protect institutional and student information.

Key measures include:

- Role-based access control.
- JWT-based authentication.
- Argon2 password hashing.
- PostgreSQL Row-Level Security.
- Dedicated database roles.
- Biometric data encryption.
- Audit logging.
- Attendance verification safeguards.
- Restricted administrative operations.

### Privacy Considerations

Biometric information is sensitive.

- Collect face data only through the appropriate enrollment and consent workflow.
- Restrict access to biometric data.
- Protect encryption keys.
- Avoid exposing raw biometric embeddings through APIs.
- Do not upload biometric images to unapproved external services.
- Preserve audit and data-retention requirements.

The development configuration must not be treated as production-ready without a security review.

---

## 18. Future Enhancements

Potential future improvements include:

- Enhanced classroom analytics.
- More detailed activity comparison reports.
- Improved timetable automation.
- Advanced faculty workload insights.
- Additional administrative reports.
- Improved mobile experience.
- More comprehensive notification workflows.
- Performance optimization for large classrooms.
- Expanded accessibility and multilingual support.

These are potential enhancements, not claims that every item is already implemented.

---

## 19. Running the Complete Project — Quick Reference

Start PostgreSQL:

```bash
cd classesphere-backend
docker compose up -d db
```

Start backend environment:

```bash
cd classesphere-backend
python -m venv .venv
```

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Configure `.env`, then apply migrations:

```bash
alembic upgrade head
```

Run backend:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open a second terminal and run frontend:

```bash
cd frontend
pnpm install
pnpm dev
```

Open the application:

```text
http://127.0.0.1:5173
```

Open API documentation:

```text
http://127.0.0.1:8000/docs
```

---

## 20. License and Acknowledgements

Class Sphere is an academic software project developed for educational and demonstration purposes.

Third-party libraries, frameworks, and model assets retain their respective licenses. Verify the license terms of each dependency and model before redistribution or commercial deployment.

---

**Project Name:** Class Sphere

**Project Type:** Smart Classroom and Academic Management System

**Frontend:** React + TypeScript + Vite

**Backend:** Python + FastAPI

**Database:** PostgreSQL

**Architecture:** Full-Stack Web Application

**Purpose:** Academic Project and Demonstration
