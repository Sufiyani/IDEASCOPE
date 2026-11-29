# 🔒 Security & Data Privacy - IdeaScope FYP

## ⚠️ CRITICAL: Sensitive Data Protection

This document outlines what data is **PROTECTED** and **NOT pushed to GitHub**.

---

## 🚫 Files NOT Committed to Git

### 1. **Excel Files with Real Data**
```
❌ *.xlsx
❌ *.xls  
❌ *.csv
❌ backend/data/raw/*
❌ backend/data/processed/*
```

**Reason:** Contains sensitive information:
- Real student names (e.g., Ali Hassan, Sara Ahmed)
- Real supervisor names (e.g., Dr. Muhammad Asif)
- Actual FYP project details
- Batch information (2022F)
- Personal identifiers

**Location:** `backend/data/raw/`
- Final Year Project Details (Batch 2022F)(1-65) (1).xlsx ❌ NOT PUSHED
- Final Year Project Details (Batch 2022F)(1-65) (2).xlsx ❌ NOT PUSHED

---

### 2. **Environment Files**
```
❌ .env
❌ .env.local
❌ .env.*.local
```

**Reason:** Contains:
- Database credentials
- API keys
- Secret tokens
- Configuration secrets

---

### 3. **Upload Files**
```
❌ uploads/*
```

**Reason:** User-uploaded documents may contain sensitive data

---

## ✅ Files SAFE to Commit

### 1. **Anonymized Seed Data (JSON)**
```
✅ backend/scripts/seed_data/categories.json
✅ backend/scripts/seed_data/past_projects_sample.json
```

**Why Safe:**
- Uses **generic/anonymized** names
- No real student identifiers
- Sample data for testing
- Educational examples only

**Example:**
```json
{
  "title": "Smart Restaurant Management System",
  "supervisor": "Dr. Muhammad Asif",  ← Generic name
  "group_members": ["Ali Hassan", "Sara Ahmed"]  ← Sample names
}
```

---

### 2. **Code Files**
```
✅ All .py files (Python code)
✅ All .ts/.tsx files (TypeScript/React)
✅ Configuration files (requirements.txt, package.json)
✅ Documentation (.md files)
```

---

## 🔐 .gitignore Configuration

Updated `.gitignore` with comprehensive protection:

```gitignore
# Sensitive Data Files
*.xlsx
*.xls
*.csv
backend/data/raw/*
backend/data/processed/*

# Environment Variables
.env
.env.local
.env.*.local

# Uploads
uploads/*

# Keep folder structure
!backend/data/raw/.gitkeep
!backend/data/processed/.gitkeep
```

---

## ✅ Verification Checklist

### Before Pushing to GitHub:

1. **Check Excel Files Are Ignored:**
   ```bash
   git status
   # Should NOT see any .xlsx files
   ```

2. **Verify with Git:**
   ```bash
   git check-ignore backend/data/raw/*.xlsx
   # Should output: .gitignore:27:backend/data/raw/*
   ```

3. **Check Environment Files:**
   ```bash
   git status | grep .env
   # Should show nothing
   ```

4. **Review Staged Files:**
   ```bash
   git diff --cached --name-only
   # Verify no sensitive files listed
   ```

---

## 🚀 For Team Members

### Setting Up Local Development:

1. **Clone Repository:**
   ```bash
   git clone <repo-url>
   cd IDEASCOPE-FYP
   ```

2. **Get Excel Files Separately:**
   - **DO NOT** share via GitHub
   - Use **secure channels**: Email, Google Drive, Teams
   - Share privately with team members only

3. **Place Files Locally:**
   ```bash
   # Copy received Excel files to:
   backend/data/raw/
   
   # These will NOT be tracked by git
   ```

4. **Verify Protection:**
   ```bash
   git status
   # Excel files should NOT appear
   ```

---

## 📊 Data Usage Strategy

### Development:
- Use **anonymized seed data** from JSON files
- Excel files stay **local only**

### Testing:
- Seed database with `seed_past_projects.py`
- Uses safe JSON data

### Production:
- Load data from **secure backend storage**
- Never rely on files in repository

---

## 🔄 Data Sharing Guidelines

### ✅ Safe to Share via GitHub:
- Source code
- Documentation
- Configuration templates
- Anonymized seed data (JSON)

### ❌ NEVER Share via GitHub:
- Excel files with real data
- .env files with credentials
- Database dumps with real data
- Any files with student/supervisor names

### 📧 Share Privately via:
- Email (encrypted if possible)
- University Google Drive
- Microsoft Teams
- Secure file sharing platforms

---

## 🎯 Summary

| Data Type | Location | Git Status | Why |
|-----------|----------|------------|-----|
| **Excel Files** | `backend/data/raw/` | ❌ IGNORED | Real names & data |
| **.env Files** | Root/backend | ❌ IGNORED | Credentials |
| **JSON Seed** | `scripts/seed_data/` | ✅ TRACKED | Anonymized |
| **Source Code** | `app/`, `src/` | ✅ TRACKED | No sensitive data |
| **Uploads** | `uploads/` | ❌ IGNORED | User data |

---

## 🛡️ Security Best Practices

1. **Never commit sensitive data**
2. **Always check `git status` before pushing**
3. **Use `.gitignore` properly**
4. **Share sensitive files through secure channels**
5. **Keep local and remote data separate**
6. **Review pull requests for accidental data leaks**

---

## 📞 Questions?

If unsure whether a file is safe to commit:
1. Check if it contains real names
2. Check if it contains credentials
3. Check if it contains personal data
4. **When in doubt, DON'T commit!**

---

**Last Updated:** November 28, 2026  
**Security Status:** ✅ PROTECTED  
**Excel Files:** ❌ NOT IN GIT  
**Seed Data:** ✅ SAFE & ANONYMIZED
