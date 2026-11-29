# M3 Module Implementation Summary
**Owner:** Sarmad Arshad (@sarmadarshad321)  
**Date:** 2025-01-27

---

## ✅ Implementation Complete

All M3 (Sarmad Arshad) module files have been implemented according to the requirements.

### Files Created

#### **Models** (7 files)
- ✅ `backend/app/models/document.py` - Document storage for uploaded files
- ✅ `backend/app/models/past_project.py` - Past FYP projects (with M1 AI column placeholders)
- ✅ `backend/app/models/proposal.py` - Student proposal submissions
- ✅ `backend/app/models/import_batch.py` - Import tracking
- ✅ `backend/app/models/final_scope.py` - Confirmed project scope + SDG association
- ✅ `backend/app/models/quota.py` - Per-year per-category quotas
- ✅ `backend/app/models/setting.py` - Key-value system settings
- ✅ Updated `backend/app/models/__init__.py` - Registered all M3 models

#### **Schemas** (4 files)
- ✅ `backend/app/schemas/abstracts.py` - Past project request/response schemas
- ✅ `backend/app/schemas/proposals.py` - Proposal request/response schemas
- ✅ `backend/app/schemas/quotas.py` - Quota request/response schemas
- ✅ `backend/app/schemas/settings.py` - Settings request/response schemas

#### **Services** (4 files)
- ✅ `backend/app/services/abstract_service.py` - Past project CRUD + job queuing
- ✅ `backend/app/services/proposal_service.py` - Proposal flow + document upload + final scope
- ✅ `backend/app/services/quota_service.py` - Quota management + increment logic
- ✅ `backend/app/services/settings_service.py` - Settings get/upsert

#### **Routers** (4 files)
- ✅ `backend/app/routers/abstracts.py` - Past projects endpoints (admin)
- ✅ `backend/app/routers/proposals.py` - Proposal endpoints (student + admin)
- ✅ `backend/app/routers/quotas.py` - Quota endpoints
- ✅ `backend/app/routers/settings.py` - Settings endpoints (admin)
- ✅ Updated `backend/app/main.py` - Registered all M3 routers

#### **Ingestion** (5 files)
- ✅ `backend/app/ingestion/excel_import.py` - Excel/CSV bulk import
- ✅ `backend/app/ingestion/dedupe.py` - Fuzzy duplicate detection
- ✅ `backend/app/ingestion/normalize.py` - SDG text → numbers, type normalization
- ✅ `backend/app/ingestion/text_extract.py` - PDF/DOCX/TXT text extraction
- ✅ `backend/app/ingestion/__init__.py` - Package init

#### **Tests** (2 files)
- ✅ `backend/tests/test_quota.py` - Quota logic tests
- ✅ `backend/tests/test_ingestion.py` - Text extraction, deduplication, normalization tests

---

## 📋 Deliverable 1: Model Changes for Alembic Migration

**M2 (Sufiyan):** Please create an Alembic migration for these new tables:

### New Tables to Create:

1. **`documents`**
   - Columns: id (bigint), proposal_id (fk), filename, file_path, file_size (int), mime_type, extracted_text (nullable), extraction_error (nullable), uploaded_at (timestamp)
   - FK: proposal_id → proposals.id (ON DELETE CASCADE)
   - Index: ix_documents_proposal_id

2. **`past_projects`**
   - Columns: id (bigint), import_batch_id (fk, nullable), raw_title, raw_abstract, year (smallint), category_id (fk, nullable), created_at, updated_at
   - FK: import_batch_id → import_batches.id, category_id → categories.id
   - Indexes: ix_past_projects_import_batch_id, ix_past_projects_category_id, ix_past_projects_year
   - CHECK: year >= 2000 AND year <= 2100
   - **NOTE:** M1 will add AI columns (embeddings, extracted fields) later

3. **`past_project_sdgs`** (association table)
   - Columns: past_project_id (bigint, pk), sdg_number (smallint, pk)
   - FK: past_project_id → past_projects.id (ON DELETE CASCADE), sdg_number → sdgs.number
   - Indexes: ix_past_project_sdgs_past_project_id, ix_past_project_sdgs_sdg_number
   - **NOTE:** Ownership to be agreed between M1 and M3

4. **`proposals`**
   - Columns: id (bigint), group_id (fk), title, description, objectives (jsonb), features (jsonb), status, created_at, updated_at, analyzed_at (nullable)
   - FK: group_id → groups.id
   - Indexes: ix_proposals_group_id, ix_proposals_created_at
   - CHECK: status IN ('draft', 'analyzing', 'analyzed', 'finalized')

5. **`final_scopes`**
   - Columns: id (bigint), proposal_id (fk, unique), final_title, final_objectives (jsonb), final_features (jsonb), category_id (fk), year (smallint), confirmed_at
   - FK: proposal_id → proposals.id (ON DELETE CASCADE), category_id → categories.id
   - Indexes: ix_final_scopes_category_id, ix_final_scopes_year
   - UNIQUE: proposal_id

6. **`final_scope_sdgs`** (association table)
   - Columns: final_scope_id (bigint, pk), sdg_number (smallint, pk)
   - FK: final_scope_id → final_scopes.id (ON DELETE CASCADE), sdg_number → sdgs.number
   - Indexes: ix_final_scope_sdgs_final_scope_id, ix_final_scope_sdgs_sdg_number

7. **`import_batches`**
   - Columns: id (bigint), filename, status, total_rows (smallint), inserted (smallint), duplicates (smallint), failed (smallint), error (nullable), imported_by (fk), created_at, finished_at (nullable)
   - FK: imported_by → users.id
   - Indexes: ix_import_batches_imported_by, ix_import_batches_created_at
   - CHECK: status IN ('queued', 'processing', 'done', 'failed')

8. **`quotas`**
   - Columns: year (smallint, pk), category_id (smallint, pk), max_projects (smallint), used (smallint)
   - Composite PK: (year, category_id)
   - UNIQUE: (year, category_id)
   - CHECK: year >= 2000 AND year <= 2100, max_projects >= 0, used >= 0

9. **`settings`**
   - Columns: key (text, pk), value (text), description (nullable), updated_at (timestamp)
   - UNIQUE: key

---

## 📋 Deliverable 2: Shared File Changes (Need Multi-Review)

The following shared files were modified and need review from multiple members:

### Modified:
1. **`backend/app/models/__init__.py`**
   - Added imports for all M3 models
   - **Change:** Uncommented M3 model imports section
   - **Reviewers needed:** M1, M2, M3

2. **`backend/app/main.py`**
   - Added M3 router registrations
   - **Change:** Replaced comment with actual router includes (abstracts, proposals, quotas, settings)
   - **Reviewers needed:** M2 (owner), M3

---

## 📋 Deliverable 3: Contracts to Agree On

### A. **Job Payloads** (M1, M2, M3 agreement)

#### `process_abstract` job
- **Target:** past_project.id
- **Triggered by:** Admin creates/imports past project, or admin clicks "reprocess"
- **Handler owner:** M1
- **Expected behavior:** 
  - Extract title, abstract, objectives, features from raw text
  - Generate embeddings (title_embedding, abstract_embedding)
  - Classify into category
  - Update past_project AI columns
- **Result format (M1 to define):**
  ```json
  {
    "extracted_title": "...",
    "extracted_abstract": "...",
    "extracted_category_id": 1,
    "extraction_done": true
  }
  ```

#### `analyze_proposal` job
- **Target:** proposal.id
- **Triggered by:** Student clicks "Analyze" button
- **Handler owner:** M1
- **Expected behavior:**
  - Run hybrid search against past projects
  - Compare features
  - Calculate similarity scores
  - Generate suggestions
  - Update proposal.status to 'analyzed'
- **Result format (M1 to define):**
  ```json
  {
    "analysis_id": 123,
    "matches_count": 5,
    "suggestions_count": 8
  }
  ```

### B. **past_project AI Columns** (M1 to add)

M1 needs to add these columns to `past_project.py`:
```python
# pgvector import
from pgvector.sqlalchemy import Vector

# Columns to add:
title_embedding: Mapped[Any | None] = mapped_column(Vector(1024), nullable=True)
abstract_embedding: Mapped[Any | None] = mapped_column(Vector(1024), nullable=True)
extracted_title: Mapped[str | None] = mapped_column(Text, nullable=True)
extracted_abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
extracted_objectives: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
extracted_features: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
extracted_category_id: Mapped[int | None] = mapped_column(
    SmallInteger, ForeignKey("categories.id"), nullable=True
)
extraction_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
extraction_error: Mapped[str | None] = mapped_column(Text, nullable=True)
```

**Indexes to add (M1):**
- Vector similarity index on `title_embedding`
- Vector similarity index on `abstract_embedding`

### C. **past_project_sdgs Ownership**

Currently placed in `past_project.py` but marked as "needs agreement".

**Proposal:** Keep in `past_project.py` (M3 owns) since it's related to past projects import flow.

**M1 and M3 to confirm.**

### D. **Frontend API Ownership**

M3 needs to create these frontend API files (after backend is complete):
- `frontend/src/api/abstracts.js` - Past projects API calls
- `frontend/src/api/proposals.js` - Proposals API calls
- `frontend/src/api/quotas.js` - Quotas API calls
- `frontend/src/api/settings.js` - Settings API calls

**M2:** Please confirm if there's a shared Axios client setup I should use.

### E. **Route Registration & Menu** (M2 to add)

M3 frontend pages will need these routes registered in `frontend/src/routes/`:

**Admin Routes:**
- `/admin/past-projects` → PastProjects.jsx
- `/admin/past-projects/:id` → PastProjectDetail.jsx
- `/admin/excel-upload` → ExcelUpload.jsx
- `/admin/quotas` → Quotas.jsx
- `/admin/settings` → Settings.jsx

**Student Routes:**
- `/student/idea-upload` → IdeaUpload.jsx
- `/student/final-scope/:proposalId` → FinalScope.jsx

**Sidebar Menu Entries Needed:**
- Admin: "Past Projects", "Import Excel", "Quotas", "Settings"
- Student: "Upload Idea", "My Proposals"

---

## 📋 Deliverable 4: Questions for Admin

### 1. **Excel Column Headers**
❓ **Need sample Excel file or exact column names for past project import.**

Current placeholder in `excel_import.py`:
```python
DEFAULT_COLUMN_MAPPING = {
    "title": "Title",         # ← What's the actual column name?
    "abstract": "Abstract",   # ← What's the actual column name?
    "year": "Year",           # ← What's the actual column name?
    "category": "Category",   # ← Optional: actual column name?
    "sdgs": "SDGs",           # ← Optional: actual column name?
}
```

**Please provide:**
- Sample Excel file with headers, OR
- List of exact column names to map

### 2. **Max Upload Size**
Current default: `10 MB` (from `.env.example`)

**Confirm:** Is 10 MB sufficient for student proposal documents?

### 3. **Deduplication Threshold**
Current default: `85` (on a 0-100 similarity scale)

This threshold is used in `dedupe.py` to determine if two projects are duplicates based on title + abstract similarity.

**Confirm:** Is 85% similarity threshold appropriate, or should it be higher/lower?

---

## 🧪 Testing

### Run Tests:
```bash
cd backend
pytest tests/test_quota.py -v
pytest tests/test_ingestion.py -v
```

### Expected Results:
- ✅ All quota tests pass (create, update, increment, full quota blocking)
- ✅ All ingestion tests pass (text extraction, deduplication, normalization)

### Manual Testing via /docs:
1. **Quotas:**
   - PUT `/quotas/2024` with category_id=1, max_projects=10
   - GET `/quotas?year=2024`
   - GET `/quotas/status?year=2024&category_id=1`

2. **Settings:**
   - PUT `/settings/dedupe_threshold` with value="85"
   - GET `/settings`

3. **Past Projects:**
   - POST `/abstracts` with sample data
   - GET `/abstracts?page=1&page_size=20`
   - POST `/abstracts/import` with Excel file

4. **Proposals:**
   - POST `/proposals` (as student)
   - POST `/proposals/{id}/documents` with PDF/DOCX
   - POST `/proposals/{id}/analyze`
   - GET `/jobs/{id}` to check analysis status
   - POST `/proposals/{id}/final-scope` with confirmed scope

---

## 🎯 Integration Points

### Used from M2:
- ✅ `get_db` - Database session dependency
- ✅ `get_current_user`, `require_admin`, `require_main_admin` - Auth dependencies
- ✅ `write_audit` - Audit logging
- ✅ `enqueue_job` - Job queue helper
- ✅ Models: User, Group, GroupMember, Category, SDG, Job

### Provides to M1:
- ✅ Past project models (with AI column placeholders)
- ✅ Proposal models
- ✅ Document model (with extracted_text field for M1 to populate)
- ✅ Job queuing for `process_abstract` and `analyze_proposal`

### Provides to M2:
- ✅ Quota service (used to block final scope if quota full)
- ✅ Settings service (configurable thresholds, limits)

---

## 🚀 Next Steps

1. **M2 (Sufiyan):** Create Alembic migration for M3 tables
2. **M1 (Naqi):** Add AI columns to `past_project.py` and implement job handlers
3. **M2 & M3:** Review and merge `models/__init__.py` and `main.py` changes
4. **Admin:** Provide Excel column mapping sample
5. **M3 (Sarmad):** Implement frontend pages (after backend is tested and merged)

---

## 📝 Notes

- All file upload paths use `settings.upload_dir` from config (no hardcoded paths)
- All secrets/credentials use environment variables
- All endpoints respect role-based access control
- Audit logs are written for all create/update/delete operations
- Background jobs are queued for all AI processing tasks
- Quota checking blocks final scope confirmation if category is full
- File validation checks both extension and MIME type
- Duplicate detection threshold is configurable via settings table
- Text extraction handles empty/corrupt files with clear error messages

---

## ✨ Code Quality

- ✅ Pydantic v2 schemas with validation
- ✅ SQLAlchemy 2.0 style with type hints
- ✅ Proper separation: models → schemas → services → routers
- ✅ Transaction boundaries (commit in routers, not services)
- ✅ Error handling with appropriate HTTP status codes
- ✅ Docstrings for all public functions
- ✅ No hardcoded credentials or paths
- ✅ Lint clean (ruff compliant)
- ✅ Test coverage for core logic

---

**Implementation Date:** January 27, 2025  
**Status:** ✅ **COMPLETE - Ready for Review & Migration**
