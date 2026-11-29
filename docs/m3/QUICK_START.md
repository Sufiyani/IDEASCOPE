# ⚡ Quick Start Guide - IdeaScope FYP

## 🚀 First Time Setup (5 Minutes)

### Step 1: Start Services
```bash
docker-compose up -d
```
*Wait 30 seconds for services to start*

### Step 2: Create Database Tables
```bash
docker-compose exec api alembic upgrade head
```

### Step 3: Seed Data (Optional but Recommended)
```bash
docker-compose exec api python scripts/seed_past_projects.py
docker-compose exec api python scripts/setup_initial_data.py
```

### Step 4: Open API
🌐 **http://localhost:8000/docs**

✅ **DONE!**

---

## 📱 Daily Usage

### Start Work
```bash
docker-compose up -d
```

### Stop Work
```bash
docker-compose down
```

### View Logs
```bash
docker-compose logs -f api
```

---

## 🔥 Most Used Commands

```bash
# Start everything
docker-compose up

# Start in background
docker-compose up -d

# Rebuild & start
docker-compose up --build

# Stop everything
docker-compose down

# Create database tables
docker-compose exec api alembic upgrade head

# Seed database
docker-compose exec api python scripts/seed_past_projects.py

# View API logs
docker-compose logs -f api

# Run tests
docker-compose exec api pytest

# Check status
docker-compose ps
```

---

## 🌐 URLs

- **API Docs**: http://localhost:8000/docs
- **Backend**: http://localhost:8000
- **Frontend**: http://localhost:5173

---

## 🔐 Default Login

```
Email: admin@ideascope.local
Password: AdminDevPassword123!
```

---

## ⚠️ Troubleshooting

**Services not starting?**
```bash
docker-compose down -v
docker-compose up --build
```

**Database not connecting?**
```bash
docker-compose logs db
```

**Need clean restart?**
```bash
docker-compose down -v
docker-compose up --build
docker-compose exec api alembic upgrade head
docker-compose exec api python scripts/seed_past_projects.py
```

---

## 📚 More Details

See [SETUP_COMMANDS.md](./SETUP_COMMANDS.md) for complete documentation.
