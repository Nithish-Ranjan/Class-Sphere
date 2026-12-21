Class Sphere
Smart Classroom Management, Attendance Monitoring and Campus Safety
Platform

Class Sphere is an academic full-stack web application for institutional
administration, faculty workflows, student services, classroom
attendance, classroom activity insights, and campus safety. It is
developed for academic demonstration.

The application uses a React frontend, a FastAPI backend, PostgreSQL,
and role-based access. It has exactly three application roles and
portals: Student, Faculty, and HOD. There is no separate HOD portal or
Administrator user role.
Project status note: This README describes the intended
architecture and documented workflows. Not every feature described as
a capability or future enhancement should be assumed to be fully
implemented, enabled, deployed, or validated. Confirm the current
code, configuration, tests, and live deployment before presenting a
feature as completed.

Table of Contents
1. Project Overview
2. User Roles and Portals
3. Key Features
4. Technology Stack
5. System Architecture
6. Project Structure
7. Prerequisites
8. Installation and Setup
9. Database Configuration
10. Environment Variables
11. Database Migrations
12. Running the Application
13. Timetable Management
14. Face Recognition and
    Attendance
15. Classroom Activity and Demonstration
    Data
16. Campus Safety and
    Notifications
17. API Documentation
18. Testing
19. Troubleshooting
20. Security and Data Privacy
21. Future Enhancements
22. License and Acknowledgements
1. Project Overview
Traditional academic workflows may rely on disconnected systems for
attendance, timetables, faculty coordination, student information,
classroom activity, and incident reporting. Class Sphere aims to bring
these workflows together in one web application backed by a centralized
database.
Main Objectives
- Simplify academic and department administration.
- Provide faculty with centralized tools for their assigned classes.
- Allow students to access their academic information.
- Support classroom attendance workflows, including assisted face
  identification where correctly configured.
- Present classroom activity information and comparisons.
- Improve communication through notifications.
- Support emergency SOS and campus incident workflows.
- Protect institutional information through authentication and
  role-based authorization.
2. User Roles and Portals
  Role                    Portal                  Main responsibility
  Student                 Student Portal          View academic
information,
attendance, activity
information, and
notifications

  Faculty / Teacher       Faculty Portal          View assigned classes
and manage classroom
workflows
HOD                     HOD Portal              Manage and monitor
department operations
Access to each module is controlled by backend authorization. Hiding a
menu item in the frontend is not a substitute for backend permission
checks.
Student Portal
The Student Portal is intended to provide:
- Student dashboard and profile.
- Class timetable.
- Attendance history and subject-wise attendance, where available.
- Classroom activity history and activity comparison.
- Notifications.
- Attendance dispute submission, if enabled.
- Emergency SOS.
- Face registration during the approved enrollment process, if
  biometric attendance is enabled.
Faculty Portal
The Faculty Portal is intended to provide:
- Faculty dashboard.
- Assigned classes and timetable.
- Class-wise attendance workflow.
- Classroom image capture or upload for attendance processing, where
  enabled.
- Attendance results and verification information.
- Class Log.
- Classroom activity information.
- Notifications and safety incident workflows.
Faculty should normally see their assigned class and subject information
rather than selecting an unrelated subject manually. The visible
terminology in the interface should use Class / Classes, not the
confusing term Session / Sessions. Internal API or database
identifiers may retain legacy names until safely migrated.
HOD Portal
The HOD Portal is intended to provide:
- Department dashboard.
- Student and faculty overview.
- Class and section management.
- Faculty assignment management.
- Timetable upload, validation, assignment, and publishing.
- Attendance overview and review workflows.
- Classroom activity overview.
- SOS and safety incident monitoring.
- Administrative or audit activity review.
Faculty records should represent actual faculty assigned to the
department and timetable. Avoid placeholder or demo faculty when
displaying real timetable assignments.
3. Key Features
3.1 Academic and Faculty Management
- Manage department faculty and their details.
- Support unique faculty identifiers and email addresses.
- Assign faculty to one or more classes and sections.
- Maintain student and class information.
- Support student reassignment and appropriate removal/deactivation
  workflows.
- Protect administrative actions with role checks and confirmation
  where necessary.
3.2 Timetable Management
- Upload a timetable image or supported timetable document.
- Extract timetable information using the configured extraction
  service.
- Review extracted subjects, faculty, days, time ranges, rooms,
  classes, and sections.
- Assign and publish timetables to the appropriate class and section.
- Validate genuine faculty and room conflicts.
- Allow independent sections to have simultaneous classes when there
  is no actual resource conflict.
Timetable extraction must not fabricate missing information. If
extraction fails, retain the uploaded file and provide a retry or
correction path rather than silently saving incomplete timetable data.
3.3 Attendance Management
- Maintain class-wise attendance records.
- Support faculty-controlled classroom attendance processing.
- Use face detection and identification only when the required models
  and configuration are available and validated.
- Represent uncertain identification separately from a confirmed
  match.
- Preserve attendance history and avoid duplicate or unintended
  overwrites.
- Provide a safe retry path when a classroom image cannot be
  processed.
3.4 Classroom Activity
- Present supported classroom activity information.
- Provide student activity history and activity comparison where
  implemented.
- Clearly distinguish simulated demonstration records from genuine
  observations.
- Do not describe demonstration records as live CCTV or AI detections.
3.5 Campus Safety
Where enabled, safety functionality may include:
- Emergency SOS reporting.
- Incident tracking and acknowledgement.
- Incident escalation and resolution.
- Incident history and notifications.
4. Technology Stack
The following technologies are documented for the project. Check the
current dependency files for the exact installed versions.
Frontend
- React 18
- TypeScript
- Vite
- Tailwind CSS
- React Router
- Axios
- Lucide React
Backend
- Python
- FastAPI
- SQLAlchemy 2.0
- Pydantic
- Uvicorn
- Alembic
- Argon2 password hashing
- JWT authentication
Database
- PostgreSQL
- PostgreSQL Row-Level Security, where configured
- UUID support
- Alembic database migrations
Face Processing
- OpenCV
- ONNX Runtime
- NumPy
- YOLO-based face detection
- ArcFace-based face embeddings
Face processing requires compatible model assets and correct
configuration. The names and paths of model files must be verified
against the actual repository and environment.
Development Tools
- Visual Studio Code
- Antigravity
- Git
- Node.js
- Python
- PostgreSQL
- Docker (optional)
5. System Architecture
Class Sphere follows a frontend--backend--database architecture.
                   CLASS SPHERE
                        |
        +---------------+---------------+
        |               |               |
     STUDENT          FACULTY           HOD
     PORTAL           PORTAL           PORTAL
        |               |               |
        +---------------+---------------+
                        |
                 ADMIN FUNCTIONS
                        |
                  REACT FRONTEND
                        |
                    AXIOS API
                        |
                  FASTAPI BACKEND
                        |
        +---------------+----------------+
        |               |                |
   AUTHENTICATION     SERVICES        API ROUTES
        |               |                |
        +---------------+----------------+
                        |
                    SQLALCHEMY
                        |
                    POSTGRESQL
Application Flow
1. A user opens the Class Sphere web application.
2. The user submits login credentials.
3. The backend validates the credentials.
4. The backend issues the configured authentication tokens.
5. The frontend loads the user's authorized portal.
6. Portal operations communicate with the backend through API requests.
7. The backend validates authentication, role, and permissions.
8. The backend reads or updates PostgreSQL data.
9. The frontend displays the authorized result.
6. Project Structure
The following is the repository structure supplied for this project. It
is a representative tree, not an exhaustive listing. Confirm names
against the checked-out repository because directories and filenames may
change between versions.
Class-Sphere-main/
├── README.md
├── .gitignore
├── classesphere-backend/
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
│   │   │       └── router.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── dependencies.py
│   │   │   ├── exceptions.py
│   │   │   ├── logging.py
│   │   │   ├── permissions.py
│   │   │   └── security.py
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   ├── alembic/
│   │   └── versions/
│   ├── scripts/
│   ├── tests/
│   ├── .env.example
│   ├── alembic.ini
│   ├── docker-compose.yml
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── pages/
│   │   │   ├── Auth/
│   │   │   ├── Faculty/
│   │   │   ├── HOD/
│   │   │   ├── Shared/
│   │   │   └── Student/
│   │   ├── services/
│   │   ├── tokens/
│   │   ├── types/
│   │   ├── utils/
│   │   ├── App.tsx
│   │   ├── index.css
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
├── mcp-server/
│   ├── src/
│   ├── scripts/
│   ├── package.json
│   └── README.md
└── docs/
    └── INTEGRATION.md
7. Prerequisites
Use the versions required by the checked-out project and dependency
lockfiles.

  Software     Documented baseline
  Python       3.12+ (confirm backend compatibility)
Node.js      20.3+
PostgreSQL   14+
pnpm         Recommended by the supplied frontend setup
Git          Stable release
Docker       Optional

Verify installations:
python --version
node --version
npm --version
pnpm --version
psql --version
Install pnpm if required:
npm install -g pnpm
8. Installation and Setup
Step 1: Clone or extract the repository
git clone YOUR_REPOSITORY_URL
cd Class-Sphere-main
If using a ZIP file, extract it and open the project root.
Step 2: Set up the backend
cd classesphere-backend
python -m venv .venv
Activate the environment.

Windows PowerShell:
.\.venv\Scripts\Activate.ps1
Windows Command Prompt:
.venv\Scripts\activate.bat
Linux/macOS:
source .venv/bin/activate
Install dependencies:
python -m pip install --upgrade pip
pip install -r requirements.txt
Step 3: Create the environment file
Windows PowerShell:
Copy-Item .env.example .env
Linux/macOS:
cp .env.example .env
Edit .env with the correct local configuration. Never commit .env,
private keys, passwords, or API keys to Git.
9. Database Configuration
Class Sphere uses PostgreSQL.
Option A: Docker
From the backend directory, inspect docker-compose.yml and then start
the configured database service:
docker compose up -d db
Check containers and logs:
docker ps
docker compose logs db
Stop the services:
docker compose down
Use the host port actually published by Docker. Do not assume it is
5432 or 5433; confirm it in docker-compose.yml and match the
.env values.
Option B: Local PostgreSQL
1. Install and start PostgreSQL.
2. Create the database configured for the project (the documented
   example uses classsphere).
3. Configure the database host, port, username, and password in .env.
4. Confirm that required extensions and privileges are available for
   migrations.
Database Roles
The supplied project documentation refers to separate roles:
- classsphere_migrator: for schema migrations.
- classsphere_app: for application runtime access.
The backend includes an initialization script:
python scripts/init_db_roles.py
Run it only after checking its requirements and configuring an
appropriate PostgreSQL administrator connection. If Docker
initialization has already created the roles, inspect the existing roles
before attempting initialization again.
Example local connection settings
The following values are examples only. Match them to your actual
PostgreSQL setup:
POSTGRES_SERVER=127.0.0.1
POSTGRES_PORT=5433
POSTGRES_DB=classsphere
POSTGRES_USER=postgres
POSTGRES_PASSWORD=YOUR_LOCAL_DATABASE_PASSWORD

DATABASE_URL=postgresql+asyncpg://classsphere_app:YOUR_APP_PASSWORD@127.0.0.1:5433/classsphere
MIGRATION_DATABASE_URL=postgresql+psycopg://classsphere_migrator:YOUR_MIGRATOR_PASSWORD@127.0.0.1:5433/classsphere
ADMIN_DATABASE_URL=postgresql+psycopg://postgres:YOUR_LOCAL_DATABASE_PASSWORD@127.0.0.1:5433/classsphere
Do not copy example passwords into a deployed environment. Confirm the
URL schemes and variable names against app/core/config.py and
.env.example.
10. Environment Variables
The backend configuration is documented in:
classesphere-backend/.env.example
classesphere-backend/app/core/config.py
Configuration categories may include:
  Variable                             Purpose
  ENVIRONMENT                        Application environment

  LOG_LEVEL                          Logging level

  POSTGRES_SERVER                    Database host

  POSTGRES_PORT                      Database port

  POSTGRES_DB                        Database name

  POSTGRES_USER                      Database administrator username

  POSTGRES_PASSWORD                  Database administrator password

  DATABASE_URL                       Runtime database connection

  MIGRATION_DATABASE_URL             Migration database connection

  JWT_ALGORITHM                      JWT signing algorithm

  JWT_PRIVATE_KEY_PATH               Private signing key path

  JWT_PUBLIC_KEY_PATH                Public verification key path

  CORS_ORIGINS                       Allowed frontend origins

  BIOMETRIC_ENCRYPTION_KEY           Biometric data encryption key

  ARCFACE_MODEL_PATH                 ArcFace ONNX model path

  YOLO_FACE_MODEL_PATH               YOLO face detector model path

  BIOMETRIC_IDENTIFICATION_ENABLED   Enables or disables biometric
identification
BIOMETRIC_THRESHOLDS_CALIBRATED    Indicates whether matching
thresholds have been calibrated
This table is a guide to configuration categories, not a replacement for
the actual .env.example. Use exact variable names and supported values
from the current code.
Deployment security
- Replace all development credentials.
- Use strong database passwords and persistent signing keys.
- Configure a secure biometric encryption key.
- Restrict CORS to the actual frontend origin.
- Keep API secrets on the backend.
- Never commit .env, private keys, or model credentials.
- Rotate any secret that has been exposed.
11. Database Migrations
Alembic manages schema changes.

From the backend directory, with the correct environment active:
alembic upgrade head
Check the current migration:
alembic current
View migration history:
alembic history
Generate a migration only after intentionally changing database models:
alembic revision --autogenerate -m "describe_schema_change"
Review the generated migration before applying it:
alembic upgrade head
Do not manually delete or recreate tables to work around a migration
failure. Back up important data before applying schema changes to a
shared or deployed database.
12. Running the Application
Run PostgreSQL, backend, and frontend as separate processes.
Terminal 1: PostgreSQL
If using Docker, start the configured database service as described
above:
cd classesphere-backend
docker compose up -d db
Terminal 2: Backend
cd classesphere-backend
Activate .venv, then run:
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
Backend base address:
http://127.0.0.1:8000
FastAPI documentation:
http://127.0.0.1:8000/docs
The exact health routes should be checked in the running API
documentation. The documented examples are:
http://127.0.0.1:8000/api/v1/health/live
http://127.0.0.1:8000/api/v1/health/ready
Terminal 3: Frontend
From the repository root:
cd frontend
pnpm install
pnpm dev
Alternatively, if using npm:
npm install
npm run dev
Frontend address (unless Vite is configured to use another port):
http://127.0.0.1:5173
The supplied setup describes a Vite proxy for /api/v1 to
http://127.0.0.1:8000. Verify vite.config.ts to confirm the current
proxy configuration.

Keep the required processes running while using the local application.
13. Timetable Management
Timetable processing involves extraction, review, validation,
assignment, and publishing.
Timetable data
A timetable entry may include:
- Day.
- Start and end time.
- Subject.
- Faculty.
- Room or laboratory.
- Class and section.
- Lab batch or other applicable grouping.
Class and section should be represented separately in the academic data
model where supported. For example, Class 5, Section B may be displayed
as 5B.
Conflict validation
Validation should identify genuine conflicts without blocking valid
parallel classes:
- Different sections may have classes at the same time when their
  assigned resources do not conflict.
- The same faculty member should not be assigned to overlapping
  classes unless an explicitly supported shared-teaching arrangement
  applies.
- The same room should not be allocated to overlapping classes.
- Parallel laboratory batches may run simultaneously when assigned to
  different rooms.
- Valid room labels such as LH-5, LAB-04, LAB-02, and LAB-01
  must be parsed correctly.
- Rows such as External Agency, P&T, NSS, PH, YOGA, or Proctoring may
  not require a normal faculty profile. Apply the project's intended
  rules rather than treating every such row as a missing-faculty
  error.
Extraction service failures
If the configured timetable extraction service (including Gemini, if
used in the current build) is unavailable, check:
- Backend API key configuration.
- Configured model name and endpoint.
- Quota, billing, and rate-limit status.
- Network access and request timeout.
- Backend error handling and frontend error display.
Do not expose the API key in frontend code or logs. Do not invent
timetable entries when extraction fails. Keep the original upload
available for retry and do not publish incomplete or unverified data.
14. Face Recognition and Attendance
Face-based attendance is dependent on the configured models, enrollment
data, and validated matching thresholds. It must not be treated as
operational merely because the application contains face-processing
code.
Intended workflow
1. A student completes the approved face registration process, where
   biometric attendance is enabled.
2. Faculty captures or uploads a classroom image for the relevant
   class.
3. The configured YOLO face detector locates faces in the image.
4. The ArcFace pipeline generates face embeddings for detected faces.
5. The identification service compares those embeddings with enrolled
   student references.
6. The attendance decision logic applies matching, uniqueness,
   image-quality, and verification safeguards.
7. Results are presented for the configured faculty workflow.
Attendance decision principles
The intended decision rules are:
- PRESENT: a registered student is confidently matched in a
  successfully processed classroom image.
- ABSENT: a registered student is not detected in a successfully
  processed and usable classroom image.
- NOT VERIFIED: a student may be present, but image quality or
  identity matching is too uncertain to make a reliable decision.
A failed or unusable image must not cause every student to be marked
absent. The workflow should request a retry or follow the explicitly
configured fallback.

A detected unknown face must not be assigned to a roster student. One
detected face must not mark multiple students present. Duplicate
detections should be suppressed.
Model and configuration requirements
The project history has referenced YOLOv8 and ArcFace/InsightFace
assets. Verify the exact model filenames, compatible input shapes,
preprocessing, and configured paths in the current repository before
use. Model assets may not be included in the repository ZIP and may need
to be supplied separately.

The supplied configuration example includes:
BIOMETRIC_MODEL_DIR=.models
ARCFACE_MODEL_PATH=.models/w600k_r50.onnx
YOLO_FACE_MODEL_PATH=.models/yolov8n-face-lindevs.onnx
BIOMETRIC_IDENTIFICATION_ENABLED=false
BIOMETRIC_THRESHOLDS_CALIBRATED=false
These are example values from the project documentation, not a guarantee
that those files exist or are the exact models currently used. Confirm
them against .env.example, configuration code, and the actual model
directory.
Safety and accuracy
- A raw cosine similarity score is not automatically a calibrated
  identity probability.
- Do not describe a threshold as an accuracy percentage unless it has
  been validated and calibrated.
- Do not claim liveness detection or anti-spoofing unless a separate,
  tested mechanism exists.
- Do not enable automatic identification until model files,
  preprocessing, thresholds, and safeguards have been validated.
- Protect enrolled biometric information and restrict access to it.
- Preserve attendance history and prevent unintended duplicate records
  or overwrites.
The visible interface should use the term Class / Classes rather
than Session / Sessions where the user-facing meaning is a class.
Existing API or database field names such as session_id may remain
internally until a deliberate, tested migration is made.
15. Classroom Activity and Demonstration Data
Activity features and comparisons should reflect only the categories
supported by the current implementation.

Where simulated records are used for an academic demonstration:
- Label them clearly as DEMO DATA.
- Do not present simulated activity as real-time CCTV detection or
  validated AI output.
- Keep demonstration data within the intended Student Activity and
  Activity Comparison areas.
- Do not seed demonstration data into attendance, student/faculty
  profiles, timetables, face registration, notifications, SOS, or
  unrelated modules.
- Make seed operations idempotent and avoid overwriting real records.
16. Campus Safety and Notifications
Where implemented and enabled, the application may provide:
- Student or faculty emergency SOS reporting.
- Incident acknowledgement and tracking.
- Incident escalation and resolution.
- Incident history.
- Role-appropriate notifications.
Emergency workflows should be tested end-to-end, including
authorization, acknowledgement, status changes, and audit records. Do
not describe an SOS workflow as an emergency-response service unless the
institution has configured and operationally validated the required
response process.
17. API Documentation
The API base path is documented as:
/api/v1
When the backend is running, use FastAPI's interactive documentation to
discover the actual registered routes and request/response schemas:
http://127.0.0.1:8000/docs
The following are API groups documented in the supplied project
material. Exact route availability may differ by version and should be
verified in the running application.

  API group                 Purpose
  /api/v1/auth            Authentication and user identity
/api/v1/students        Student operations
/api/v1/faculty         Faculty operations
/api/v1/hod             Department and HOD operations
/api/v1/admin           Institution administration
/api/v1/incidents       Safety and SOS incidents
/api/v1/notifications   Notification operations
/api/v1/health          Health checks
Authentication routes documented
POST /api/v1/auth/login
POST /api/v1/auth/refresh
POST /api/v1/auth/logout
GET  /api/v1/auth/me
Example student routes documented
GET  /api/v1/students/dashboard
GET  /api/v1/students/profile
GET  /api/v1/students/class-companion
GET  /api/v1/students/attendance/history
GET  /api/v1/students/attendance/subject-wise
GET  /api/v1/students/activity
GET  /api/v1/students/activity/comparison
POST /api/v1/students/sos
GET  /api/v1/students/notifications
Example faculty routes documented
GET  /api/v1/faculty/dashboard
GET  /api/v1/faculty/timetable
GET  /api/v1/faculty/today-classes
POST /api/v1/faculty/attendance/start
GET  /api/v1/faculty/attendance/{session_id}
POST /api/v1/faculty/attendance/{session_id}/finalize
POST /api/v1/faculty/face-detection
The {session_id} path parameter above is retained as an example of an
internal API identifier from the supplied documentation. The user-facing
interface should use the term Class where appropriate; do not rename
API routes without checking all callers and database dependencies.
Example HOD routes documented
GET /api/v1/hod/dashboard
GET /api/v1/hod/student-overview
GET /api/v1/hod/faculty-overview
GET /api/v1/hod/class-overview
GET /api/v1/hod/timetable
GET /api/v1/hod/timetable/workspace
Use /docs as the authoritative reference for the running backend
version.
18. Testing
Run tests against an isolated test database. Never run destructive
integration tests against a database containing important manual or
production records.
Backend tests
From the backend directory:
pytest -v
Concise output:
pytest -q
Run one test module:
pytest tests/test_01_schema_and_extensions.py -v
The exact test filename must exist in the checked-out version.
Frontend checks
From the frontend directory:
pnpm typecheck
pnpm build
If using npm, use the equivalent scripts defined in package.json:
npm run typecheck
npm run build
Areas to test
Depending on what is implemented in the current version, test coverage
may include:
- Database schema and extensions.
- Timetable validation and conflicts.
- Tenant and database access controls.
- Demo fixture immutability.
- Attendance disputes and finalization.
- Idempotency.
- SOS lifecycle.
- Audit integrity.
- Authentication and password security.
- Role authorization.
- Student and faculty operations.
- Face registration and identification.
- HOD timetable management.
Check the repository's tests/ directory and test configuration for the
actual test inventory.
19. Troubleshooting
Backend cannot connect to PostgreSQL
Check that PostgreSQL is running:
docker ps
Verify the database host, port, name, credentials, and connection URL in
.env. Confirm that the host port matches the port published by Docker.
Frontend cannot reach backend
- Confirm that FastAPI is running at the configured address.
- Check the Vite proxy in vite.config.ts.
- Check CORS configuration for deployed environments.
- Restart the affected service after configuration changes.
Database migration fails
Check:
alembic current
alembic history
Verify the migration database URL and the migration role's privileges.
Review the actual migration error before changing the schema.
Python dependency errors
Activate the project's virtual environment and run:
pip install -r requirements.txt
Use a Python version supported by the installed dependencies.
Node dependency errors
From the frontend directory, use the package manager matching the
lockfile:
pnpm install
Face recognition is not working
Check:
- Model files exist at the configured paths.
- Model formats and input shapes are compatible.
- ONNX Runtime and required image libraries are installed.
- Image preprocessing matches the selected models.
- Biometric encryption configuration is valid.
- Identification is enabled only after validation.
- Matching thresholds have been calibrated.
Do not disable safeguards simply to make the workflow return a result.
Timetable extraction service is unavailable
Check backend logs without printing secret values. Verify the configured
API key, model and endpoint, quota, billing, network connectivity, and
timeout settings. Keep the uploaded timetable available for retry. Do
not fabricate extracted data.
Port already in use
Choose another available port and update the frontend proxy or
environment configuration so the frontend points to the actual backend
address.
20. Security and Data Privacy
Class Sphere documents the following security controls, subject to
implementation and configuration:
- Role-based authentication and authorization.
- JWT-based authentication.
- Argon2 password hashing.
- PostgreSQL Row-Level Security, where enabled.
- Separate database roles.
- Biometric data encryption.
- Audit logging.
- Attendance verification safeguards.
- Restricted HOD and other role-authorized operations.
Privacy considerations
Biometric information and student records are sensitive.
- Collect face data only through an approved enrollment and consent
  process.
- Restrict access to biometric data.
- Protect encryption keys and signing keys.
- Avoid returning raw biometric embeddings through public APIs.
- Do not send biometric images to unapproved external services.
- Define retention and deletion policies appropriate to institutional
  requirements.
- Use HTTPS in deployed environments.
- Keep secrets out of source control, frontend bundles, logs, and
  screenshots.
- Review database permissions and tenant isolation before production
  use.
Development settings are not automatically production-ready. Complete a
security review before handling real institutional or biometric data.
21. Future Enhancements
Potential future enhancements include:
- More detailed classroom analytics.
- Expanded activity comparison reports.
- Improved timetable automation and extraction resilience.
- Faculty workload insights.
- Additional administrative reports.
- Improved mobile accessibility.
- Expanded notification workflows.
- Performance improvements for larger classrooms.
- Additional language support.
These are possible future improvements, not claims that the
functionality is already implemented.
22. License and Acknowledgements
Class Sphere is an academic software project developed for educational
and demonstration purposes.

Third-party libraries, frameworks, and model assets retain their
respective licenses. Review the license terms of every dependency and
model before redistribution or commercial deployment.
Quick Start Reference
After configuring PostgreSQL and .env, run the following in separate
terminals.

Terminal 1 --- Database (Docker example):
cd classesphere-backend
docker compose up -d db
Terminal 2 --- Backend:
cd classesphere-backend
# Activate .venv first
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
Terminal 3 --- Frontend:
cd frontend
pnpm install
pnpm dev
Open:
- Frontend: http://127.0.0.1:5173
- Backend API docs: http://127.0.0.1:8000/docs
Project: Class Sphere
Project type: Smart Classroom and Academic Management System
Frontend: React + TypeScript + Vite
Backend: Python + FastAPI
Database: PostgreSQL
Architecture: Full-stack web application
Purpose: Academic project and demonstration
