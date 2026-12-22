# Class Sphere

### Smart Classroom Management, Attendance Monitoring & Campus Safety Platform

Class Sphere is a full-stack web application designed to simplify academic administration, improve faculty coordination, streamline student services, and support smarter classroom management.

The platform brings essential academic activities into one centralized system through three dedicated portals: **HOD, Faculty, and Student**.

---

## Table of Contents

1. [Overview](#-overview)
2. [Objectives](#-project-objectives)
3. [User Portals](#-user-portals)
4. [Key Features](#-key-features)
5. [Technology Stack](#-technology-stack)
6. [System Architecture](#-system-architecture)
7. [Project Structure](#-project-structure)
8. [Installation and Setup](#-installation-and-setup)
9. [Running the Application](#-running-the-application)
10. [Attendance Workflow](#-attendance-workflow)
11. [API Documentation](#-api-documentation)
12. [Project Scope](#-project-scope)
13. [Future Enhancements](#-future-enhancements)

---

## 📌 Overview

Traditional academic environments often depend on separate systems for attendance, timetable management, faculty coordination, student information, and campus safety.

Class Sphere aims to bring these activities together into a single platform.

It provides department-level monitoring, faculty classroom tools, student academic information, face-based attendance processing, classroom activity insights, and emergency reporting.

The project is developed as an academic project and demonstration platform.

## 🎯 Project Objectives

- Centralize academic and departmental activities.
- Simplify timetable management and faculty assignments.
- Reduce manual attendance-related work.
- Provide students with easy access to academic information.
- Enable faculty to manage their assigned classes efficiently.
- Present classroom activity insights and comparisons.
- Improve communication through notifications.
- Support emergency reporting through SOS functionality.

---

## 👥 User Portals

Class Sphere consists of three independent role-based portals.

### 1. HOD Portal

Designed for Heads of Department to manage and monitor departmental activities.

**Features:**
- Department dashboard.
- Faculty management and assignments.
- Student overview and management.
- Timetable upload, extraction, and assignment.
- Class-wise attendance monitoring.
- Faculty overview.
- Classroom activity overview.
- Alerts and notifications.
- SOS monitoring.
- Review and monitoring facilities.

### 2. Faculty Portal

Designed to simplify everyday classroom activities and faculty responsibilities.

**Features:**
- Faculty dashboard.
- Assigned classes and timetable.
- Classroom attendance processing.
- Classroom image capture and upload.
- Attendance verification.
- Class Log.
- Student activity monitoring.
- Activity comparison.
- Notifications.
- SOS functionality.

### 3. Student Portal

Designed to give students access to their academic information and classroom-related insights.

**Features:**
- Student dashboard.
- Personal academic information.
- Class timetable.
- Attendance history.
- Student activity overview.
- Activity comparison.
- Notifications.
- Emergency SOS.
- Face registration for attendance identification.

---

## 🚀 Key Features

### Smart Timetable Management

- Upload timetable images for extraction.
- Extract subjects, faculty names, timings, rooms, and classes.
- Assign timetables to the appropriate classes and faculty.
- Review and validate extracted information.
- Identify faculty and classroom scheduling conflicts.
- Support multiple sections and class assignments.

### Face-Based Attendance Monitoring

Class Sphere uses face detection and recognition technologies to support classroom attendance processing.

**Workflow:**
1. Students register their face during the initial registration process.
2. Faculty captures or uploads a classroom photograph.
3. The system detects faces in the classroom image.
4. Detected faces are compared with registered student face data.
5. Attendance results are generated based on identification confidence.

**Attendance Status:**

| Status | Description |
|---|---|
| PRESENT | Student is confidently identified. |
| ABSENT | Student is not detected in a successfully processed classroom image. |
| NOT VERIFIED | Identification is uncertain due to image quality or insufficient confidence. |

### Classroom Activity Monitoring

Provides classroom activity information through student activity records and comparison views.

Supported demonstration categories include:
- Attentive behaviour.
- Talking.
- Phone usage.
- Other supported activity categories.

### Activity Comparison

- View individual student activity.
- Compare activity across students.
- Observe activity patterns.
- Review historical activity information.

### Campus Safety and SOS

- Emergency SOS reporting.
- Incident notifications.
- Incident monitoring.
- Safety-related updates.
- Incident status tracking.

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| UI Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Authentication | JWT |
| Password Security | Argon2 |
| Face Detection | YOLOv8 |
| Face Recognition | ArcFace |
| Image Processing | OpenCV, NumPy |
| API Communication | Axios |
| Development Tools | VS Code, Git |

---

## 🏗️ System Architecture

Class Sphere follows a three-tier architecture.

```text
                 CLASS SPHERE
                       |
          +------------+------------+
          |            |            |
       STUDENT       FACULTY        HOD
       PORTAL        PORTAL       PORTAL
          |            |            |
          +------------+------------+
                       |
                REACT FRONTEND
                       |
                  AXIOS API
                       |
                FASTAPI BACKEND
                       |
          +------------+------------+
          |            |            |
     AUTHENTICATION  API SERVICES  FACE PROCESSING
          |            |            |
          +------------+------------+
                       |
                  SQLALCHEMY
                       |
                  POSTGRESQL
```

**Application Flow:**

1. User accesses the Class Sphere application.
2. User logs in through the authentication system.
3. The backend validates the user's credentials and role.
4. The appropriate portal is displayed.
5. The frontend communicates with the backend through API requests.
6. The backend processes requests and interacts with the database.
7. Updated information is returned to the frontend.

---

## 📂 Project Structure

```text
Class-Sphere/
│
├── backend/
│   ├── app/
│   ├── alembic/
│   ├── tests/
│   ├── requirements.txt
│   └── ...
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   │   ├── HOD/
│   │   │   ├── Faculty/
│   │   │   ├── Student/
│   │   │   └── Auth/
│   │   ├── services/
│   │   ├── hooks/
│   │   └── ...
│   ├── package.json
│   └── ...
│
├── .env.example
├── .gitignore
├── README.md
└── run.txt
```

*The structure above highlights the main project directories. Refer to the repository for the complete file structure.*

---

## 💻 Installation and Setup

### Prerequisites

Make sure the following software is installed:

- Python
- Node.js and npm
- PostgreSQL
- Git

### Step 1: Clone the Repository

```bash
git clone https://github.com/Nithish-Ranjan/Class-Sphere.git

cd Class-Sphere
```

### Step 2: Backend Setup

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

Install the backend dependencies:

```bash
pip install -r requirements.txt
```

### Step 3: Environment Configuration

Configure the environment variables using the provided `.env.example` file.

Create your local `.env` file and configure the required values, including:

- PostgreSQL database connection.
- Authentication settings.
- Required API keys.
- Face recognition model paths.
- Other backend configuration.

Never upload passwords, private keys, or API secrets to GitHub.

### Step 4: Database Setup

Make sure PostgreSQL is running and the configured database exists.

Apply database migrations using Alembic:

```bash
alembic upgrade head
```

### Step 5: Frontend Setup

Open another terminal:

```bash
cd frontend

npm install
```

---

## ▶️ Running the Application

Both the frontend and backend must be running.

**Terminal 1 – Backend**

```bash
cd backend

uvicorn app.main:app --reload
```

Backend:

```text
http://127.0.0.1:8000
```

**Terminal 2 – Frontend**

```bash
cd frontend

npm run dev
```

Open the frontend address displayed in your terminal, usually:

```text
http://localhost:5173
```

For additional project-specific execution instructions, refer to `run.txt`.

---

## 🔌 API Documentation

Class Sphere uses FastAPI to provide backend API services.

Once the backend is running, access the interactive API documentation:

**Swagger UI:**

http://127.0.0.1:8000/docs

**ReDoc:**

http://127.0.0.1:8000/redoc

The API documentation provides information about available endpoints, request parameters, and response formats.

---

## 📋 Project Scope

Class Sphere is developed for academic purposes and demonstration.

The project focuses on integrating academic administration, faculty workflows, student services, attendance processing, classroom activity insights, and campus safety into a single platform.

Certain features, particularly classroom activity insights, may use simulated demonstration records. Such records should be clearly identified as demonstration data and not represented as actual CCTV-based AI observations.

Face recognition and automated attendance depend on the availability and configuration of the required models.

---

## 🔮 Future Enhancements

- Improved classroom activity detection.
- Enhanced face recognition under different lighting conditions.
- Advanced academic performance analytics.
- Expanded reporting and visualization.
- Improved mobile accessibility.
- Additional institutional integrations.

---

## 👨‍💻 Development Team

**Project:** Class Sphere

**Domain:** Smart Education / Academic Management

**Project Type:** Academic Mini Project

**Repository:** [Nithish-Ranjan/Class-Sphere](https://github.com/Nithish-Ranjan/Class-Sphere)

---

## 📄 License

This project is developed for academic and educational demonstration purposes.

Refer to the repository for licensing information.
