# Incident Tracker

A containerized incident management application built with React, FastAPI and PostgreSQL.

Incident Tracker provides a centralized interface for creating, assigning, tracking and managing operational incidents, with server-side authentication and role-based access control.

## Application Overview

The application follows a three-tier architecture:

```text
                 Users / Browser
                       |
                       | HTTP :8080
                       v
              +-------------------+
              |    Frontend       |
              | React + TypeScript|
              | Nginx (non-root)  |
              +-------------------+
                       |
                       | Internal app_net
                       v
              +-------------------+
              |     Backend       |
              | FastAPI + Uvicorn |
              +-------------------+
                       |
                       | Internal data_net
                       v
              +-------------------+
              |    PostgreSQL     |
              | Persistent Volume |
              +-------------------+
```

Only the frontend is published to the host. The backend and database communicate over private Docker networks.

## Features

- Incident creation, assignment, editing and status transitions.
- Dashboard for incident visibility and operational activity.
- User management and role-based access control.
- Server-side authentication and session management.
- CSRF protection for state-changing requests.
- Password hashing using scrypt.
- Account lockout and login rate limiting.
- Health checks for application services.
- Persistent PostgreSQL storage.
- Containerized deployment using Docker Compose.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS |
| Web server / reverse proxy | Nginx |
| Backend API | Python, FastAPI, Uvicorn |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy |
| Containerization | Docker |
| Orchestration | Docker Compose |
| Testing | unittest, pytest |

## Architecture and Container Design

The application runs as three independent services:

**Frontend**
- Builds the React application into static assets.
- Serves the application using unprivileged Nginx.
- Proxies API requests to the backend.
- Applies HTTP security headers and request rate limits.

**Backend**
- Provides REST API endpoints using FastAPI.
- Handles authentication, authorization and incident operations.
- Runs as a non-root user.
- Uses a read-only container filesystem with a temporary writable directory.

**Database**
- Uses PostgreSQL for persistent application data.
- Stores data in a named Docker volume.
- Is not directly exposed through a host port.
- Is accessible through the backend's private network.

## Docker Network Design

Three Docker networks provide service isolation:

| Network | Connected services | Purpose |
|---|---|---|
| edge | Frontend | Host-facing application access |
| app_net | Frontend, Backend | Frontend-to-backend communication |
| data_net | Backend, Database | Backend-to-database communication |

The database is not directly connected to the frontend network.

Docker service names are used for internal DNS resolution rather than fixed container IP addresses.

## Getting Started

### Prerequisites

- Docker Engine or Docker Desktop
- Docker Compose v2
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Karunakaran000/incident-tracker.git
cd incident-tracker
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and configure:

```dotenv
POSTGRES_USER=tracker
POSTGRES_PASSWORD=replace-with-a-strong-random-password
POSTGRES_DB=tracker

ADMIN_EMAIL=admin@example.com
ADMIN_NAME=Administrator
ADMIN_PASSWORD=replace-with-a-strong-admin-password

COOKIE_SECURE=false
BIND_ADDR=127.0.0.1
FRONTEND_PORT=8080
```

Use unique, strong passwords. Never commit `.env` to Git.

### 3. Build and start the application

```bash
docker compose up --build -d
```

### 4. Verify service status

```bash
docker compose ps
```

Check application health:

```bash
curl -i http://127.0.0.1:8080/api/health
```

Expected API response:

```json
{"status":"ok"}
```

Open the application:

http://localhost:8080

Sign in using the administrator credentials configured during initial setup.

## Useful Docker Operations

View running services:

```bash
docker compose ps
```

View application logs:

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

View resource consumption:

```bash
docker stats
```

Inspect container health:

```bash
docker inspect incident-tracker-backend-1
```

Stop the application without deleting persistent data:

```bash
docker compose down
```

**Warning:** This command deletes the database volume and its data:

```bash
docker compose down -v
```

## Testing

### Backend tests

The backend Dockerfile provides a dedicated test stage.

```bash
docker build --target test -t incident-tracker-backend:test ./backend
```

This runs the backend unit tests and pytest suite during the image build.

### Frontend validation

```bash
cd frontend
npm ci
npm run build
```

The build performs TypeScript validation and creates the production frontend assets.

## Security Controls

The project implements several application and container security controls:

| Area | Implementation |
|---|---|
| Authentication | Server-side sessions |
| Password storage | Scrypt password hashing |
| Session cookies | HttpOnly and SameSite settings |
| CSRF | Per-session token and Origin validation |
| Brute-force protection | Account lockout and Nginx rate limiting |
| Authorization | API-enforced role-based access control |
| Container privileges | Non-root application users where configured |
| Filesystem | Read-only backend root filesystem |
| Linux capabilities | Dropped from application containers |
| Network isolation | Internal Docker networks |
| HTTP security | Content Security Policy and additional security headers |
| Database persistence | Docker named volume |

These controls provide a security-focused baseline, not a guarantee that the application is production-ready.

## Production Considerations

Before deploying to a production environment, additional work should include:

- HTTPS/TLS termination.
- Managed secrets rather than plain environment variables.
- Centralized log collection and monitoring.
- Automated database backups and verified restore procedures.
- Resource limits and load testing.
- Vulnerability scanning of application dependencies and container images.
- A controlled deployment and rollback strategy.
- Database migration and disaster recovery planning.

## Project Goals

This project demonstrates practical implementation of:

- Three-tier application architecture.
- Docker multi-stage builds.
- Docker Compose service orchestration.
- Container health checks and troubleshooting.
- Persistent database storage.
- Docker network isolation.
- Container security hardening.
- Application testing and release management.

## License

Add a license file if you intend to permit reuse or redistribution. Otherwise, specify the project's intended usage terms.
