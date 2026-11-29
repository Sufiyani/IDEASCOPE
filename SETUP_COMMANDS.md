# 🚀 IdeaScope FYP - Setup & Run Commands

Complete guide for running the project, database setup, and seeding data.

---

## 📋 Prerequisites

1. **Docker Desktop** installed and running
2. **Python 3.11+** installed
3. **Git** installed

---

## 🏃 Quick Start (All-in-One)

```bash
# Start entire project with Docker
docker-compose up --build

# Project will be available at:
# Backend API: http://localhost:8000
# Frontend: http://localhost:5173 (if frontend profile enabled)
```

---

## 🐳 Docker Commands

### 1. **Start Project (Backend + Database)**
```bash
docker-compose up
```

### 2. **Start with Rebuild**
```bash
docker-compose up --build
```

### 3. **Start in Background (Detached)**
```bash
docker-compose up -d
```

### 4. **Stop Project**
```bash
docker-compose down
```

### 5. **Stop & Remove Volumes (Clean Restart)**
```bash
docker-compose down -v
```

### 6. **View Logs**
```bash
# All services
docker-compose logs -f

# Backend only
docker-compose logs -f api

# Database only
docker-compose logs -f db
```

### 7. **Check Running Services**
```bash
docker-compose ps
```

---

## 🗄️ Database Commands (Alembic Migrations)

### Method 1: Using Docker (Recommended)

#### 1. **Run Migrations (Create Tables)**
```bash
# Enter backend container
docker-compose exec api bash

# Inside container, run migrations
alembic upgrade head

# Exit container
exit
```

#### One-liner:
```bash
docker-compose exec api alembic upgrade head
```

### Method 2: Local Python (Without Docker)

#### Setup:
```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows PowerShell:
.venv\Scripts\Activate.ps1

# Windows CMD:
.venv\Scripts\activate.bat

# Install dependencies
pip install -r requirements.txt
```

#### Run Migrations:
```bash
# Make sure you're in backend folder
cd backend

# Activate venv (if not already)
.venv\Scripts\Activate.ps1

# Run migrations
alembic upgrade head
```

---

## 🌱 Database Seeding Commands

### 1. **Seed Past Projects & Categories**

#### Using Docker:
```bash
# Method A: One command
docker-compose exec api python scripts/seed_past_projects.py

# Method B: Enter container first
docker-compose exec api bash
python scripts/seed_past_projects.py
exit
```

#### Local Python:
```bash
cd backend
.venv\Scripts\Activate.ps1
python scripts/seed_past_projects.py
```

**What it does:**
- Creates 12 categories
- Creates 30 past FYP projects (Batch 2022F)
- Creates 150+ features

---

### 2. **Setup Initial Admin User**

#### Using Docker:
```bash
docker-compose exec api python scripts/setup_initial_data.py
```

#### Local Python:
```bash
cd backend
python scripts/setup_initial_data.py
```

**Creates:**
- Main admin user (from .env: `MAIN_ADMIN_EMAIL`)
- System settings
- Default quotas

---

### 3. **Reset Database (Clean Start)**

#### Using Docker:
```bash
docker-compose exec api python scripts/reset_dev_db.py
```

#### Local Python:
```bash
cd backend
python scripts/reset_dev_db.py
```

**Warning:** This deletes ALL data!

---

## 📊 Complete Setup Flow (First Time)

### Step 1: Start Docker Services
```bash
# Start database and backend
docker-compose up -d
```

### Step 2: Wait for Services to be Ready
```bash
# Check status
docker-compose ps

# Wait until all services are "healthy" or "running"
```

### Step 3: Run Database Migrations
```bash
# Create all tables
docker-compose exec api alembic upgrade head
```

### Step 4: Seed Database
```bash
# Add categories and past projects
docker-compose exec api python scripts/seed_past_projects.py

# Add admin user and settings
docker-compose exec api python scripts/setup_initial_data.py
```

### Step 5: Verify
```bash
# Check API health
curl http://localhost:8000/api/health

# Or open in browser:
# http://localhost:8000/docs (Swagger UI)
```

---

## 🔧 Development Commands

### Backend (FastAPI)

#### Start Backend Locally (Without Docker):
```bash
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

#### Run Tests:
```bash
cd backend
pytest

# With coverage
pytest --cov=app tests/
```

---

### Frontend (React)

#### Start Frontend:
```bash
cd frontend
npm install
npm run dev
```

---

## 🐛 Troubleshooting Commands

### 1. **Check Database Connection**
```bash
# Enter database container
docker-compose exec db psql -U ideascope -d ideascope

# Inside PostgreSQL:
\dt          # List all tables
\d+ users    # Describe users table
\q           # Exit
```

### 2. **View Current Migration Status**
```bash
docker-compose exec api alembic current
```

### 3. **View Migration History**
```bash
docker-compose exec api alembic history
```

### 4. **Rollback Last Migration**
```bash
docker-compose exec api alembic downgrade -1
```

### 5. **Rebuild Specific Service**
```bash
# Rebuild backend only
docker-compose up --build api

# Rebuild database only
docker-compose up --build db
```

### 6. **Clear Docker Cache & Restart**
```bash
docker-compose down -v
docker system prune -a
docker-compose up --build
```

---

## 📁 Project Structure & Commands

```
IDEASCOPE FYP/
├── backend/
│   ├── alembic/              # Migration files
│   │   └── versions/         # Migration scripts
│   ├── app/                  # Application code
│   ├── scripts/              # Utility scripts
│   │   ├── seed_data/        # JSON seed files
│   │   ├── seed_past_projects.py
│   │   ├── setup_initial_data.py
│   │   └── reset_dev_db.py
│   ├── tests/                # Test files
│   ├── requirements.txt      # Python dependencies
│   └── alembic.ini          # Alembic config
│
├── frontend/                 # React frontend
├── docker-compose.yml        # Docker orchestration
└── .env                      # Environment variables
```

---

## 🎯 Common Workflows

### Starting Work (Daily):
```bash
# 1. Start services
docker-compose up -d

# 2. Check logs
docker-compose logs -f api

# 3. Work on code...

# 4. Stop when done
docker-compose down
```

### After Pulling New Code:
```bash
# 1. Rebuild containers
docker-compose up --build -d

# 2. Run new migrations
docker-compose exec api alembic upgrade head

# 3. Restart services
docker-compose restart
```

### Before Pushing Code:
```bash
# 1. Run tests
docker-compose exec api pytest

# 2. Check linting
docker-compose exec api ruff check .

# 3. Verify migrations
docker-compose exec api alembic current
```

---

## 📌 Quick Reference

| Task | Command |
|------|---------|
| **Start project** | `docker-compose up` |
| **Stop project** | `docker-compose down` |
| **Create tables** | `docker-compose exec api alembic upgrade head` |
| **Seed data** | `docker-compose exec api python scripts/seed_past_projects.py` |
| **View logs** | `docker-compose logs -f api` |
| **Run tests** | `docker-compose exec api pytest` |
| **API Docs** | http://localhost:8000/docs |
| **Reset DB** | `docker-compose exec api python scripts/reset_dev_db.py` |

---

## 🌐 URLs

- **Backend API**: http://localhost:8000
- **API Documentation (Swagger)**: http://localhost:8000/docs
- **API Documentation (ReDoc)**: http://localhost:8000/redoc
- **Frontend** (if enabled): http://localhost:5173
- **Database**: localhost:5433 (external port)

---

## 🔐 Default Credentials

```
Admin User:
Email: admin@ideascope.local
Password: AdminDevPassword123!

Database:
User: ideascope
Password: devpassword123
Database: ideascope
Port: 5433
```

---

## 💡 Tips

1. **Always run migrations after pulling new code**
2. **Use `-d` flag for detached mode (background)**
3. **Use `--build` when Dockerfile or requirements change**
4. **Check logs if service fails to start**
5. **Seed data is optional but recommended for testing**

---

**Last Updated:** November 28, 2026  
**Project:** IdeaScope FYP  
**Module:** M3 (Sarmad Arshad)
