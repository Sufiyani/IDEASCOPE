# ✅ Correct Commands for IdeaScope FYP

## 🎯 Complete Setup Flow (Recommended by Team)

### Step 1: Start Services
```bash
docker compose up -d --build db api worker
```

**What it does:**
- Starts **database** (PostgreSQL with pgvector)
- Starts **API backend** (FastAPI server)
- Starts **worker** (Background job processor)
- `--build` rebuilds images if Dockerfile changed
- `-d` runs in detached mode (background)

---

### Step 2: Create Database Tables (Alembic Migrations)
```bash
docker compose exec api alembic upgrade head
```

**What it does:**
- Runs all migration files from `backend/alembic/versions/`
- Creates all tables in database:
  - `users`, `groups`, `proposals`, `documents`
  - `past_projects`, `past_project_features`
  - `categories`, `sdgs`, `quotas`, `settings`
  - `import_batches`, `similar_matches`, `suggestions`
  - `audit_logs`, `llm_usage`, `refresh_tokens`
  - And more...

---

### Step 3: Seed Initial Data (Categories, SDGs, Admin)
```bash
docker compose exec api python -m scripts.setup_initial_data
```

**What it seeds:**
- ✅ **12 Categories** (Web, Mobile, IoT, AI/ML, etc.)
- ✅ **17 SDGs** (UN Sustainable Development Goals)
- ✅ **Admin User** (from .env file)
  - Email: `admin@ideascope.local`
  - Password: `AdminDevPassword123!`
  - Role: `admin`
  - `is_main_admin: true`

**Note:** `python -m scripts.setup_initial_data` is better than `python scripts/setup_initial_data.py` because it properly handles Python module imports.

---

### Step 4: Seed Past Projects (M3 Module - Optional but Recommended)
```bash
docker compose exec api python -m scripts.seed_past_projects
```

**What it seeds:**
- ✅ **30 Past FYP Projects** (Batch 2022F with real data)
- ✅ **150+ Features** (linked to projects)
- ✅ Updates categories if needed

**Use Case:** Needed for similarity detection, feature suggestions, and duplicate checking APIs.

---

## 🔄 Two Seed Scripts Comparison

| Script | Owner | What it Seeds | When to Use |
|--------|-------|---------------|-------------|
| `setup_initial_data.py` | M2 (Sufiyaan) | Categories, SDGs, Admin user | **Always** (required for system) |
| `seed_past_projects.py` | M3 (Sarmad) | Past projects, Features | Optional (for M3 APIs) |

---

## 📋 Complete First-Time Setup (Copy-Paste)

```bash
# 1. Start services
docker compose up -d --build db api worker

# 2. Wait 30 seconds for services to be healthy
docker compose ps

# 3. Create all tables
docker compose exec api alembic upgrade head

# 4. Seed categories, SDGs, admin (REQUIRED)
docker compose exec api python -m scripts.setup_initial_data

# 5. Seed past projects (OPTIONAL - for M3 APIs)
docker compose exec api python -m scripts.seed_past_projects

# 6. Verify - open in browser
# http://localhost:8000/docs
```

---

## 🎯 Daily Workflow

### Start Work:
```bash
docker compose up -d --build db api worker
```

### Stop Work:
```bash
docker compose down
```

### View Logs:
```bash
# All services
docker compose logs -f

# API only
docker compose logs -f api

# Worker only
docker compose logs -f worker

# Database only
docker compose logs -f db
```

---

## 🔧 Useful Commands

### Check Service Status:
```bash
docker compose ps
```

### Restart Specific Service:
```bash
docker compose restart api
docker compose restart worker
docker compose restart db
```

### Rebuild Specific Service:
```bash
docker compose up -d --build api
```

### Access Database:
```bash
docker compose exec db psql -U ideascope -d ideascope
```

Inside PostgreSQL:
```sql
\dt                           -- List all tables
\d+ past_projects            -- Describe table
SELECT COUNT(*) FROM past_projects;  -- Check data
\q                            -- Exit
```

---

## 🧪 Testing Commands

### Run All Tests:
```bash
docker compose exec api pytest
```

### Run Specific Test File:
```bash
docker compose exec api pytest tests/test_quota.py
```

### Run with Coverage:
```bash
docker compose exec api pytest --cov=app tests/
```

---

## 🆘 Troubleshooting

### Services Not Starting:
```bash
docker compose down -v
docker compose up -d --build db api worker
```

### Tables Not Created:
```bash
docker compose exec api alembic upgrade head
```

### Seed Data Failed:
```bash
# Check which script failed
docker compose logs api

# Re-run specific seed
docker compose exec api python -m scripts.setup_initial_data
```

### Database Connection Error:
```bash
# Check database logs
docker compose logs db

# Restart database
docker compose restart db

# Verify connection
docker compose exec db pg_isready -U ideascope
```

### Need Fresh Start:
```bash
# Nuclear option - deletes everything
docker compose down -v
docker compose up -d --build db api worker
docker compose exec api alembic upgrade head
docker compose exec api python -m scripts.setup_initial_data
docker compose exec api python -m scripts.seed_past_projects
```

---

## 🌐 URLs & Credentials

### URLs:
- **API Docs**: http://localhost:8000/docs
- **Backend API**: http://localhost:8000
- **ReDoc**: http://localhost:8000/redoc

### Default Login:
```
Email: admin@ideascope.local
Password: AdminDevPassword123!
```

### Database Access:
```
Host: localhost
Port: 5433
User: ideascope
Password: devpassword123
Database: ideascope
```

---

## ⚡ Quick Reference

| Task | Command |
|------|---------|
| **Start all** | `docker compose up -d --build db api worker` |
| **Stop all** | `docker compose down` |
| **Create tables** | `docker compose exec api alembic upgrade head` |
| **Seed admin** | `docker compose exec api python -m scripts.setup_initial_data` |
| **Seed projects** | `docker compose exec api python -m scripts.seed_past_projects` |
| **View logs** | `docker compose logs -f api` |
| **Run tests** | `docker compose exec api pytest` |
| **Check status** | `docker compose ps` |
| **Fresh restart** | `docker compose down -v && docker compose up -d --build db api worker` |

---

## 💡 Pro Tips

1. **Always use `-m` flag**: `python -m scripts.setup_initial_data` is better than `python scripts/setup_initial_data.py`

2. **Check logs if something fails**:
   ```bash
   docker compose logs -f api
   ```

3. **Verify data after seeding**:
   ```bash
   docker compose exec db psql -U ideascope -d ideascope -c "SELECT COUNT(*) FROM categories;"
   docker compose exec db psql -U ideascope -d ideascope -c "SELECT COUNT(*) FROM past_projects;"
   ```

4. **Service order matters**: Start `db` before `api`, start `api` before `worker`

5. **Use `--build` when you pull new code** to ensure images are updated

---

## 📊 Expected Output After Seeding

### After `setup_initial_data`:
```
=== IdeaScope: setup_initial_data ===

-- Seeding reference data --
  [created] category 1: Web Development
  [created] category 2: Mobile Development
  ... (12 categories total)
  [created] SDG 1: No Poverty
  [created] SDG 2: Zero Hunger
  ... (17 SDGs total)

-- Creating main admin --
  [created] main admin: admin (admin@ideascope.local)

Done.
```

### After `seed_past_projects`:
```
============================================================
🌱 SEEDING DATABASE WITH REAL FYP DATA (BATCH 2022F)
============================================================

✅ Database tables created/verified

🔄 Seeding categories...
  ⏭️  Category already exists: Web Development
  ... (12 categories)
✅ Categories seeded successfully!

🔄 Seeding past projects from Batch 2022F...
  ✅ Added project: Smart Restaurant Management System
  ✅ Added project: AI-Powered Health Monitoring System
  ... (30 projects total)
✅ Past projects seeded successfully!

============================================================
📊 SEEDING COMPLETED SUCCESSFULLY!
============================================================
  📁 Total Categories: 12
  📝 Total Projects: 30
  ⚙️  Total Features: 150
============================================================
```

---

**Last Updated:** November 28, 2026  
**Team Member Commands:** Verified ✅  
**All Scripts:** Working ✅
