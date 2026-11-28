# Backend Data Directory

## ⚠️ IMPORTANT: Data Privacy & Security

This directory contains **sensitive data files** that should **NOT** be committed to version control.

## 📂 Directory Structure

```
data/
├── raw/              # Original Excel/CSV files (IGNORED by git)
├── processed/        # Cleaned/transformed data (IGNORED by git)
└── sample/           # Sample/test data (optional)
```

## 🔒 Privacy Protection

### Files IGNORED by Git:
- `*.xlsx` - Excel files
- `*.xls` - Excel files  
- `*.csv` - CSV files
- All files in `raw/` and `processed/` directories

**Reason:** These files contain:
- Real student names
- Supervisor names
- Project details
- Personal information

## 📥 For Development Setup

### Step 1: Add Your Data Files Locally
```bash
# Copy Excel files to raw folder
cp "Final Year Project Details.xlsx" backend/data/raw/

# These files will NOT be tracked by git
```

### Step 2: Verify Files Are Ignored
```bash
git status

# You should NOT see Excel files in the list
```

## 📊 Using Data in Project

### Option 1: Use Seed Data (Anonymized)
```bash
# Seed data is in scripts/seed_data/ (safe to commit)
python scripts/seed_past_projects.py
```

### Option 2: Import Excel (Local Development Only)
```bash
# API endpoint for importing Excel files
POST /api/abstracts/import-excel
```

## 🚀 For Production

**Production servers should:**
1. Have their own secure data storage
2. Load data from encrypted/secure sources
3. Never rely on files in git repository
4. Use environment-specific data locations

## 📝 Notes

- Always keep sensitive data files in this directory (they're protected)
- Never commit Excel files with real student/supervisor data
- Use anonymized seed data for testing/demo purposes
- Share data files through secure channels (not GitHub)

---

**Security First! 🔐**
