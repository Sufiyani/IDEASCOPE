# Implementation Plan: M3 M1 Review Fixes (3rd Round)

**Workflow**: wf_bf4ee49a617d840b  
**Task**: Fix 5 issues in M3 module so PR #16 can merge. This is the 3rd M1 review round.

## Overview

This plan addresses all 5 items from the reviewer's requirements:
1. **CRITICAL**: Excel Import Endpoint + Worker
2. **MEDIUM**: Quotas table redesign  
3. **MEDIUM**: Analysis job trigger
4. **MINOR**: final_scopes missing columns
5. **MINOR**: File cleanup and formatting

Each item is ordered by dependency. By end of this plan, the codebase will be buildable, all tests will pass, and the Excel import flow will be fully functional.

---

## Decision Notes

**Excel import design**:
- The batch label (e.g. '2022F') is NOT in Excel; it comes from the form field on POST /import and is stored in import_batches.batch + past_projects.batch.
- Column mapping uses actual Excel headers: ID (or index), Project Title, Project Category (maps to project_type, not categories FK), Project Related to SDG, Project Abstract.
- Year field removed (no Year column in Excel); batch value used instead.
- Deduplication via existing app.ingestion.dedupe.is_duplicate() (title + abstract fuzzy match).
- Worker pattern: endpoint saves file, creates import_batches row, enqueues 'import_file' job. Worker reads file, inserts projects, and for each NEW project enqueues 'process_abstract' job.
- Admin-only access via require_admin dependency injection (pattern used elsewhere in users router).

**Quotas redesign**:
- Current model (entity_type, period, limit_requests, used_tokens) is API request/token limits; completely replaced.
- New schema: year, kind ('category' | 'sdg'), category_id/sdg_number FKs, max_count.
- One Alembic migration (0005) to drop old quotas, create new structure, seed defaults for all categories and SDGs.
- Quota warning text from this table (e.g. "E-Health: 14 of 15 accepted"); AI reads this table.

**Final scopes missing columns**:
- Add version (SMALLINT, default 1), is_current (BOOLEAN, default true), objectives (JSONB), confirmed_by (BIGINT FK→users).
- One Alembic migration (0006) adds these columns with defaults for existing rows; keeps data valid.

**Analysis job trigger**:
- proposal_service.trigger_analysis() sets status 'analyzing' but never queues a job. Add enqueue_job call.
- Implement handle_analyze_proposal(db, job) in app/worker/tasks.py (placeholder; actual AI pipeline is M1's job).

---

## Implementation Steps

### 1. Fix excel_import.py imports and column mapping
   
   **What**: Fix the broken import of PastProjectSDG (lives in past_project_sdg.py as past_project_sdgs table, not PastProjectSDG class). Update DEFAULT_COLUMN_MAPPING to match actual Excel columns from requirements.
   
   **Files**: d:\IDEASCOPE FYP\backend\app\ingestion\excel_import.py
   
   **Changes**:
   - Remove `from app.models.past_project import PastProjectSDG` (doesn't exist as a class).
   - Add `from app.models.past_project_sdg import past_project_sdgs` (the Table object) or use ORM insert pattern instead.
   - Update DEFAULT_COLUMN_MAPPING to match spec:
     ```python
     DEFAULT_COLUMN_MAPPING = {
         "id": "ID",                           # Excel row ID or index
         "title": "Project Title",
         "abstract": "Project Abstract",
         "project_type": "Project Category",   # NOTE: maps to project_type, not categories FK
         "sdgs": "Project Related to SDG",
     }
     ```
   - Remove Year column logic from _process_row(); batch comes from the form field, not Excel.
   - Remove raw_title, raw_abstract references (not actual columns on PastProject; use title, abstract).
   
   **Verify**: `cd backend && python -c "from app.ingestion.excel_import import import_excel_file; print('OK')"` — no import errors.

---

### 2. Create worker/tasks.py with handle_import_file and handle_analyze_proposal

   **What**: Create app/worker/tasks.py with two handler functions:
   - `handle_import_file(db: Session, job: Job)`: reads the file (path stored in job or batch), inserts projects, enqueues 'process_abstract' jobs.
   - `handle_analyze_proposal(db: Session, job: Job)`: placeholder for analysis (M1 will implement).
   - Optionally `handle_process_abstract(db: Session, job: Job)`: placeholder (M1 will implement).
   
   **Files**: d:\IDEASCOPE FYP\backend\app\worker\tasks.py (create)
   
   **Design**:
   - Each handler signature: `def handle_xxx(db: Session, job: Job) -> None`
   - handle_import_file:
     - Fetch ImportBatch by job.target_id.
     - Construct file path from batch.file_name (or store full path in a job metadata column; for now assume file_name is the path).
     - Call import_excel_file(db, file_path, batch.id, job.created_by).
     - Catch exceptions, update batch.status to 'failed', batch.error.
     - For each NEW (non-duplicate) project inserted, call enqueue_job(db, 'process_abstract', proj.id, job.created_by).
     - Commit changes.
   - handle_analyze_proposal:
     - Fetch Proposal by job.target_id.
     - Placeholder: log "Analyzing proposal {proposal.id}", set proposal.status = 'analyzed' (or leave for M1).
   - handle_process_abstract:
     - Placeholder: log "Processing abstract {project.id}".
   
   **Verify**: `cd backend && python -c "from app.worker.tasks import handle_import_file, handle_analyze_proposal; print('OK')"` — no import errors.

---

### 3. Update worker/registry.py to include handle_import_file from tasks

   **What**: The registry already has imports for 'import_file', 'process_abstract', 'analyze_proposal'. Update to import handle_import_file from app.worker.tasks instead of (or in addition to) excel_import.
   
   **Files**: d:\IDEASCOPE FYP\backend\app\worker\registry.py
   
   **Changes**:
   - For 'import_file': import from app.worker.tasks (not from excel_import).
   - For 'process_abstract' and 'analyze_proposal': import from app.worker.tasks (they may be stubs or M1 implementations).
   
   **Example**:
   ```python
   if job_type == "import_file":
       try:
           from app.worker.tasks import handle_import_file
           return handle_import_file
       except (ImportError, AttributeError):
           return None
   ```
   
   **Verify**: `cd backend && python -c "from app.worker.registry import get_handler; print(get_handler('import_file'))"` — returns the function, not None.

---

### 4. Update routers/abstracts.py POST /import endpoint

   **What**: Replace the 501 "temporarily disabled" endpoint with real import logic. Add admin-only access.
   
   **Files**: d:\IDEASCOPE FYP\backend\app\routers\abstracts.py
   
   **Changes**:
   - Add `batch: str = Form(...)` parameter to capture batch label (e.g., '2022F') from form data.
   - Add `current_admin: Annotated[User, Depends(require_admin)]` to enforce admin-only access.
   - Instead of raising 501, implement:
     1. Validate file (is Excel or CSV).
     2. Save file to a temporary location (e.g., /tmp/imports/<batch_id>_<filename>).
     3. Create ImportBatch record (file_name, batch, uploaded_by, status='queued').
     4. Call enqueue_job(db, 'import_file', batch.id, current_admin.id).
     5. db.commit().
     6. Return ImportBatchResponse with batch.id and status.
   - Response status: 202 ACCEPTED (already defined).
   
   **New imports**:
   ```python
   from app.core.deps import require_admin
   from app.worker.queue import enqueue_job
   from fastapi import Form
   ```
   
   **Verify**: `cd backend && pytest tests/api/test_abstracts.py::test_import_excel -v` (new test; see step 7).

---

### 5. Update ImportBatch model to store file path

   **What**: The model currently has file_name (just filename), but we need to store the full path for the worker to read. Decide: add file_path column, or store in file_name?
   
   **Files**: d:\IDEASCOPE FYP\backend\app\models\import_batch.py
   
   **Decision**: For simplicity, file_name can store the full path, or add a new file_path column. Choose: **add file_path column** (backward compatible). Migration: alter table in next migration (0005 or 0006, with quotas).
   
   **Alternative**: For this PR, just use file_name as full path (simpler, no migration). Do this.
   
   **Verify**: No explicit test; verified in step 2 (worker reads file_name as path).

---

### 6. Update proposal_service.py trigger_analysis to enqueue job

   **What**: After setting status to 'analyzing', add enqueue_job call.
   
   **Files**: d:\IDEASCOPE FYP\backend\app\services\proposal_service.py
   
   **Changes**:
   - In trigger_analysis() method, after `proposal.status = "analyzing"` and before commit, add:
     ```python
     from app.worker.queue import enqueue_job
     enqueue_job(self.db, "analyze_proposal", proposal.id, created_by=<user_id>)
     ```
   - Caller (router) must pass user_id. Update signature or fetch from context.
   
   **Verify**: `cd backend && grep -n "enqueue_job" app/services/proposal_service.py` — line exists.

---

### 7. Create Alembic migration 0005: redesign quotas table

   **What**: Replace the old quotas table (entity_type, period, limit_requests, etc.) with new design (year, kind, category_id/sdg_number, max_count).
   
   **Files**: d:\IDEASCOPE FYP\backend\alembic\versions\0005_quotas_redesign.py (create)
   
   **Migration logic**:
   - upgrade():
     1. Drop old quotas table (or rename to quotas_old for safety).
     2. Create new quotas table:
        ```
        id BIGINT PK,
        year SMALLINT NOT NULL,
        kind TEXT NOT NULL (check: 'category' or 'sdg'),
        category_id SMALLINT FK→categories (nullable),
        sdg_number SMALLINT FK→sdgs (nullable),
        max_count SMALLINT ≥ 0 (default 15),
        created_at TIMESTAMPTZ,
        updated_at TIMESTAMPTZ
        ```
     3. Create unique constraint: (year, kind, category_id, sdg_number).
     4. Seed quotas: for each category and SDG, insert a row for current year (e.g., 2024 or 2025) with max_count=15.
   - downgrade():
     1. Drop new quotas table.
     2. Restore old quotas table (or error if quotas_old doesn't exist).
   
   **Seed logic**: 
   - Query categories and sdgs tables.
   - For each category: insert (year=CURRENT_YEAR, kind='category', category_id=cat.id, sdg_number=NULL, max_count=15).
   - For each SDG: insert (year=CURRENT_YEAR, kind='sdg', category_id=NULL, sdg_number=sdg.number, max_count=15).
   
   **Verify**: `cd backend && alembic upgrade head` — migration succeeds, no errors.

---

### 8. Update models/quota.py to match new schema

   **What**: Replace the old Quota model with new one.
   
   **Files**: d:\IDEASCOPE FYP\backend\app\models\quota.py
   
   **New schema**:
   ```python
   class Quota(Base):
       __tablename__ = "quotas"
       __table_args__ = (UniqueConstraint("year", "kind", "category_id", "sdg_number"),)
       
       id: Mapped[int] = mapped_column(BigInteger, PK)
       year: Mapped[int] = mapped_column(SmallInteger, NOT NULL)
       kind: Mapped[str] = mapped_column(Text, NOT NULL)  # 'category' or 'sdg'
       category_id: Mapped[int | None] = mapped_column(SmallInteger, FK→categories, nullable)
       sdg_number: Mapped[int | None] = mapped_column(SmallInteger, FK→sdgs, nullable)
       max_count: Mapped[int] = mapped_column(SmallInteger, NOT NULL, default=15)
       created_at, updated_at: standard timestamps
   ```
   
   **Verify**: `cd backend && python -c "from app.models.quota import Quota; print(Quota.__table__.columns.keys())"` — columns match spec.

---

### 9. Add version, is_current, objectives, confirmed_by to final_scopes

   **What**: Create Alembic migration 0006 to add missing columns.
   
   **Files**: d:\IDEASCOPE FYP\backend\alembic\versions\0006_final_scopes_columns.py (create)
   
   **Migration logic**:
   - upgrade():
     1. Add version SMALLINT DEFAULT 1.
     2. Add is_current BOOLEAN DEFAULT true.
     3. Add objectives JSONB DEFAULT '{}'.
     4. Add confirmed_by BIGINT FK→users (nullable).
   - downgrade():
     1. Drop the four columns.
   
   **Verify**: `cd backend && alembic upgrade head` — migration succeeds.

---

### 10. Update models/final_scope.py with new columns

   **What**: Add version, is_current, objectives, confirmed_by fields.
   
   **Files**: d:\IDEASCOPE FYP\backend\app\models\final_scope.py
   
   **Changes**:
   ```python
   version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
   is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
   objectives: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
   confirmed_by: Mapped[int | None] = mapped_column(
       BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
   )
   ```
   
   **Relationships**: add `confirmed_by_user: Mapped[User | None] = relationship("User")`.
   
   **Verify**: `cd backend && python -c "from app.models.final_scope import FinalScope; print([c.name for c in FinalScope.__table__.columns])"` — columns include version, is_current, objectives, confirmed_by.

---

### 11. Move M1_REVIEW_COMPLETE.md and QUOTA_TESTS_FIX.md to docs/m3/

   **What**: Move two .md files from project root to docs/m3/.
   
   **Files**:
   - Move: d:\IDEASCOPE FYP\M1_REVIEW_COMPLETE.md → d:\IDEASCOPE FYP\docs\m3\M1_REVIEW_COMPLETE.md
   - Move: d:\IDEASCOPE FYP\QUOTA_TESTS_FIX.md → d:\IDEASCOPE FYP\docs\m3\QUOTA_TESTS_FIX.md
   
   **Verify**: `ls docs/m3/*.md` — both files present.

---

### 12. Run ruff format and ruff check

   **What**: Format and lint the backend.
   
   **Files**: Backend (all)
   
   **Commands**:
   - `cd backend && ruff format .` — auto-format all files.
   - `cd backend && ruff check . --fix` — auto-fix lint issues.
   - `cd backend && ruff check .` — verify no remaining issues.
   
   **Verify**: `cd backend && ruff check . --exit-zero` outputs 0 issues.

---

### 13. Close PRs #11 through #15 via gh CLI

   **What**: Close old PRs (everything is in #16).
   
   **Files**: None (GitHub operations).
   
   **Commands**:
   ```bash
   gh pr close 11 --comment "Superseded by #16"
   gh pr close 12 --comment "Superseded by #16"
   gh pr close 13 --comment "Superseded by #16"
   gh pr close 14 --comment "Superseded by #16"
   gh pr close 15 --comment "Superseded by #16"
   ```
   
   **Fallback**: If gh is not available, note in output for manual closure.
   
   **Verify**: Visit GitHub and confirm all 5 PRs are closed.

---

### 14. Create test for Excel import (small sample file)

   **What**: Add a test that imports a small sample Excel file and verifies projects appear in DB.
   
   **Files**: d:\IDEASCOPE FYP\backend\tests\api\test_abstracts.py (create or extend)
   
   **Test design**:
   - Fixture: create a small sample Excel file with 3-5 projects (title, project category, abstract, sdg).
   - POST /abstracts/import with admin token, file, and batch='2024F'.
   - Assert response status 202 ACCEPTED and batch.id returned.
   - Wait or poll for job to complete (simple sleep + re-query).
   - GET /abstracts, filter by batch='2024F'.
   - Assert projects appear with correct fields.
   
   **Example columns in Excel**:
   | ID | Project Title | Project Category | Project Related to SDG | Project Abstract |
   |----|----|----|----|---|
   | 1 | Web App for Health | web | SDG 3 | A platform for health ... |
   | 2 | ML for Crops | ml | SDG 2 | A system predicting crop yields ... |
   | 3 | IoT for Water | iot | SDG 6 | Monitors water quality ... |
   
   **Verify**: `cd backend && pytest tests/api/test_abstracts.py::test_import_excel -v` — test passes.

---

### 15. Run full test suite to verify no regressions

   **What**: Run all tests to ensure no breakage.
   
   **Files**: Backend (all tests)
   
   **Command**: `cd backend && pytest --tb=short -v` or `python -m pytest`.
   
   **Expected**: All 96+ existing tests pass (plus new Excel import test). No failures.
   
   **Verify**: Exit code 0, test count ≥ 97 (original 96 + new import test).

---

### 16. Verify in Docker: admin login → upload Excel → check GET /abstracts

   **What**: End-to-end verification in Docker before final push.
   
   **Commands**:
   ```bash
   cd /path/to/project
   docker compose up -d
   # Wait 10 seconds for services to start
   curl -X POST http://localhost:8000/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"AdminDevPassword123!"}'
   # Extract access_token
   
   curl -X POST http://localhost:8000/abstracts/import \
     -H "Authorization: Bearer <token>" \
     -F "file=@sample.xlsx" \
     -F "batch=2024F"
   # Assert response 202, batch.id returned
   
   # Give job time to process
   sleep 5
   
   curl -X GET "http://localhost:8000/abstracts?batch=2024F" \
     -H "Authorization: Bearer <token>"
   # Assert projects appear in list
   ```
   
   **Verify**: All three requests succeed; projects visible in GET /abstracts after import.

---

## Verification Summary

After completing all 16 steps, verify:

1. **Build**: `cd backend && python -m py_compile app/**/*.py` — no syntax errors.
2. **Migrations**: `cd backend && alembic upgrade head` — succeeds, no SQL errors.
3. **Imports**: `python -c "from app.routers.abstracts import router; from app.worker.tasks import handle_import_file; print('OK')"` — no import errors.
4. **Tests**: `cd backend && pytest -v` — all tests pass, ≥97 count.
5. **Linting**: `cd backend && ruff check .` — 0 errors.
6. **Docker**: Admin login, POST /import, GET /abstracts — projects appear.
7. **Files**: docs/m3/M1_REVIEW_COMPLETE.md and docs/m3/QUOTA_TESTS_FIX.md exist.
8. **PRs**: #11–#15 closed on GitHub.

---

## Notes

- **File upload path**: For now, store uploaded files in a temp directory (e.g., /tmp/ideascope_imports/ on Linux, %TEMP%\ideascope_imports\ on Windows). Worker reads from there. M2 may harden this with proper file storage.
- **Batch field**: Captured from form field on /import endpoint, NOT from Excel. Example: "2024F" (batch code for Spring 2024).
- **Worker job execution**: The existing worker runner (app/worker/runner.py) polls the jobs table and calls handlers from registry. No changes needed to runner; just the handler registration.
- **Admin-only**: Use require_admin dependency (already defined in core/deps.py, used in users router).
- **AI handlers**: handle_process_abstract and handle_analyze_proposal are stubs in tasks.py for now. M1 will implement the actual pipelines.
- **Column mapping**: Hardcoded in excel_import.py for now. Can be made configurable later via settings table.

---

## Success Criteria

✅ Excel import endpoint returns 202, creates ImportBatch, enqueues job  
✅ Worker processes import_file job, reads Excel, inserts projects, enqueues process_abstract jobs  
✅ Deduplication works (fuzzy match title+abstract)  
✅ Quotas table redesigned, seeded, model updated  
✅ final_scopes has version, is_current, objectives, confirmed_by columns  
✅ Proposal analysis job enqueued on trigger_analysis  
✅ All 96+ existing tests pass + new import test passes  
✅ Ruff formatting clean  
✅ Docker end-to-end: admin login → upload Excel → verify projects in GET /abstracts  
✅ PRs #11–#15 closed  

---

**Owner**: Member 3 (Sarmad Arshad)  
**Review Cycle**: 3rd round M1 review before merge to PR #16
