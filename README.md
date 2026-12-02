
# TalentFlow – Hiring & Onboarding Platform

![CI Status](https://github.com/MehnazH/TalentFlow/actions/workflows/ci.yml/badge.svg)

## Project Overview

TalentFlow is a full-stack recruitment and onboarding platform designed to simplify HR operations, from candidate applications to employee onboarding.

## Key Features

### Applicant Tracking System (ATS)
- Add, edit and manage candidates.
- Upload and download resumes.
- Search and filter candidates.
- Track recruitment status.

### Automated Interview Scheduling
- Automatic and manual scheduling.
- Interview conflict detection.
- Interviewer and meeting link management.
- Interview status tracking.

### Digital Offer Letters
- Generate downloadable PDF offer letters.
- Manage salary, designation and joining dates.
- Track offer acceptance and rejection.
- Automatically initiate onboarding upon acceptance.

### Paperless Onboarding
- Upload and verify employee documents.
- Manage onboarding tasks.
- Track onboarding progress.

### Security
- Password hashing using Bcrypt.
- Session-based authentication.
- CSRF protection.
- Environment-based credential management.
- Protected application routes.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | MySQL 8.0 |
| ORM | SQLAlchemy |
| Authentication | Flask-Login, Flask-Bcrypt |
| PDF Generation | ReportLab |
| Application Server | Gunicorn |
| Containerization | Docker, Docker Compose |
| Continuous Integration | GitHub Actions |
| Version Control | Git, GitHub |

## System Architecture

Browser
    |
    v
Flask Application (Docker Container)
    |
    v
MySQL Database (Docker Container)
    |
    v
Persistent Docker Volume

Uploaded documents are stored in a separate persistent volume.

## Installation Using Docker

### Prerequisites

- Git
- Docker Desktop
- Docker Compose

### Step 1: Clone the repository

    git clone https://github.com/MehnazH/TalentFlow.git
    cd TalentFlow

### Step 2: Configure environment variables

Create a file named .env.docker with the following fields:

    SECRET_KEY=your_random_secret
    DB_USER=talentflow_user
    DB_PASSWORD=your_database_password
    DB_HOST=db
    DB_PORT=3306
    DB_NAME=talentflow_db
    MYSQL_ROOT_PASSWORD=your_root_password

Replace the placeholders with unique, secure values.

### Step 3: Build and run

    docker compose --env-file .env.docker up --build -d

### Step 4: Access the application

Open http://localhost:5000 in your browser.

Register a new HR account to access the dashboard.

### Stop the application

    docker compose --env-file .env.docker down

## GitHub Actions

The continuous integration workflow automatically:

- Checks out the source code.
- Generates temporary environment credentials.
- Builds Docker images.
- Starts Flask and MySQL containers.
- Performs an application availability test.
- Cleans up test containers and volumes.

## Project Structure

    TalentFlow/
    ├── .github/
    │   └── workflows/
    │       └── ci.yml
    ├── app/
    │   ├── static/
    │   ├── templates/
    │   ├── __init__.py
    │   ├── auth.py
    │   ├── models.py
    │   └── routes.py
    ├── config.py
    ├── run.py
    ├── requirements.txt
    ├── Dockerfile
    ├── docker-compose.yml
    ├── .dockerignore
    ├── .gitignore
    └── README.md

## Current Scope and Limitations

- Designed as an internship demonstration project.
- Interview scheduling uses internal availability checks.
- Offer letters are generated as PDFs without electronic signatures.
- Onboarding is managed by HR administrators.
- Docker deployment is local.
- GitHub Actions provides CI and basic smoke testing.
- Production deployment requires additional security hardening.

## Future Enhancements

- Email notifications.
- External calendar integration.
- Electronic signatures.
- Employee self-service portal.
- Role-based access control.
- Cloud deployment.
- Comprehensive automated testing.

## Developer

Shaik Mehnaz Hassan

BSc (Hons) Computer Science

RV University, Bangalore

## Conclusion

TalentFlow demonstrates the integration of full-stack development, relational database management, recruitment automation, containerization and continuous integration into a unified HR management platform.
