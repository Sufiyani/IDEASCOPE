# Implementation Plan: M3 Final Fixes for PR #16 Merge

**Task**: Complete remaining M3 issues. Most work is done; only specific gaps remain.

**Current Status**: 
- ✅ 95% complete (endpoints, workers, models, migrations, tests all in place)
- 🔴 1 critical issue: batch label not propagated to PastProject records
- ⚠️ 2 minor issues: root .md file duplicates, ruff formatting

---

## CRITICAL ISSUE: Batch Label Propagation

### Root Cause
The batch label (e.g., "2022F") flows correctly from endpoint → ImportBatch.batch, but is NOT passed to imported PastProject.batch records. Currently, every imported project gets `batch=""` (empty string).

### Why This Matters
- PastProject.batch is used for filtering, reporting, and tracking which cohort a project belongs to
- The design spec requires batch to be "2022F", "2023S", etc. — not empty
- Without this, projects are silently wrong in the database

### Technical Details

**Current flow**:
1. Endpoint receives batch="2022F" from form ✅
2. ImportBatch(batch="2022F") created and stored ✅
3. enqueue_job(import_file, batch.id) ✅
4. Worker fetches batch and calls: `import_excel_file(db, file_path, batch_id, actor_id)` ❌ **Missing batch label**
5. _process_row creates: `PastProject(batch="")` ❌ **Should be "2022F"**

**Solution**: In import_excel_file, we already fetch the ImportBatch record. Just grab batch.batch and pass it to _process_row.

---

## IMPLEMENTATION PLAN

Each step leaves the codebase buildable and testable. Steps are ordered by dependency.

---

- [ ] 1. Fix batch label propagation in excel_import.py

      **What**: Modify import_excel_file to fetch batch label from ImportBatch record and pass it to _process_row.

      **Files**: d:\IDEASCOPE FYP\backend\app\ingestion\excel_import.py

      **Changes**:
      1. Inside import_excel_file(), after fetching the batch record (line ~88), extract the batch label:
         ```python
         batch = db.get(ImportBatch, batch_id)
         if batch:
             batch.status = "processing"
             db.flush()
         batch_label = batch.batch if batch else ""  # Extract batch label
         ```
      2. Update the _process_row() call (line ~110) to pass batch_label:
         ```python
         # OLD:
         _process_row(db, row, col_map, batch_id, actor_id, result)
         # NEW:
         _process_row(db, row, col_map, batch_id, batch_label, actor_id, result)
         ```
      3. Update _process_row() signature (line ~137) to accept batch_label:
         ```python
         def _process_row(
             db: Session,
             row: pd.Series,
             col_map: dict[str, str],
             batch_id: int,
             batch_label: str,  # NEW: add this parameter
             actor_id: int,
             result: ImportResult,
         ) -> None:
         ```
      4. Update PastProject creation (line ~186) to use batch_label:
         ```python
         # OLD:
         proj = PastProject(
             import_batch_id=batch_id,
             title=title,
             abstract=abstract,
             project_type=project_type,
             content_hash=content_hash,
             batch="",  # Will be set by endpoint from form
         )
         # NEW:
         proj = PastProject(
             import_batch_id=batch_id,
             title=title,
             abstract=abstract,
             project_type=project_type,
             content_hash=content_hash,
             batch=batch_label,  # Use the batch label from ImportBatch
         )
         ```

      **Verify**:
      - Edit the file and confirm changes
      - `cd backend && python -c "from app.ingestion.excel_import import import_excel_file; import inspect; sig = inspect.signature(import_excel_file); print(sig)"` — verify signature shows no change (function takes same params)
      - `cd backend && python -c "from app.ingestion.excel_import import _process_row; import inspect; sig = inspect.signature(_process_row); assert 'batch_label' in sig.parameters; print('OK')"` — verify batch_label parameter exists

---

- [ ] 2. Delete root-level markdown file duplicates

      **What**: Remove M1_REVIEW_COMPLETE.md and QUOTA_TESTS_FIX.md from workspace root (keep the ones in docs/m3/).

      **Files to delete**:
      - d:\IDEASCOPE FYP\M1_REVIEW_COMPLETE.md
      - d:\IDEASCOPE FYP\QUOTA_TESTS_FIX.md

      **Verify**:
      - `dir d:\IDEASCOPE FYP\*.md` should NOT show M1_REVIEW_COMPLETE or QUOTA_TESTS_FIX
      - `dir d:\IDEASCOPE FYP\docs\m3\*.md` should show both files present

---

- [ ] 3. Run ruff format on backend

      **What**: Format all Python files with ruff and fix any style violations.

      **Files**: d:\IDEASCOPE FYP\backend (all .py files)

      **Commands**:
      ```
      cd d:\IDEASCOPE FYP\backend
      python -m pip install ruff  (if not installed)
      python -m ruff format .
      python -m ruff check . --fix
      ```

      **Verify**:
      - `cd backend && python -m ruff check .` — no violations reported

---

- [ ] 4. Close GitHub PRs #11–#15

      **What**: Use `gh` CLI to close old PRs, referencing PR #16.

      **Commands**:
      ```
      gh pr close 11 --comment "Superseded by #16. All changes merged there."
      gh pr close 12 --comment "Superseded by #16. All changes merged there."
      gh pr close 13 --comment "Superseded by #16. All changes merged there."
      gh pr close 14 --comment "Superseded by #16. All changes merged there."
      gh pr close 15 --comment "Superseded by #16. All changes merged there."
      ```

      **Verify**:
      - GitHub web UI shows PRs #11–#15 as "Closed"

---

- [ ] 5. Run full test suite to verify everything works

      **What**: Build Docker, run migrations, run full pytest suite, and manual smoke test.

      **Commands**:
      ```
      cd d:\IDEASCOPE FYP
      docker compose build
      docker compose up -d
      docker compose exec backend python -m alembic upgrade head
      docker compose exec backend python -m pytest tests/ -v --tb=short
      ```

      **Manual smoke test** (in browser or curl):
      1. POST /auth/login with admin credentials → get access_token
      2. POST /abstracts/import with:
         - file: sample Excel with columns: ID, Project Title, Project Category, Project Related to SDG, Project Abstract
         - batch: "2024F"
         - auth header: Bearer {token}
         → Expect 202 response with batch="2024F", status="queued"
      3. Wait 2-3 seconds for worker to process
      4. GET /abstracts → Expect projects with batch="2024F" to appear
      5. Check database: `SELECT batch, title FROM past_projects ORDER BY id DESC LIMIT 5` → batch should be "2024F", not ""

      **Verify**:
      - All pytest tests pass (expect ≥151 tests)
      - Manual smoke test shows batch label correctly populated
      - No errors in Docker logs

---

## ACCEPTANCE CRITERIA

Work is complete when:
- [ ] excel_import.py batch_label parameter added and used in _process_row
- [ ] Root .md files deleted (duplicates removed from workspace root)
- [ ] Ruff format run, no violations remain
- [ ] GitHub PRs #11–#15 closed via gh CLI
- [ ] All 151+ pytest tests pass
- [ ] Manual smoke test: file → 202 → projects with correct batch appear in DB
- [ ] Git repo is clean (no uncommitted changes after fixes)

---

## NOTES

- The endpoint and worker registry are already correct. Only the data propagation inside import_excel_file needs fixing.
- If ruff not installed, use `pip install ruff` before running step 3.
- If `gh` CLI not available, manual PR closes can be done via GitHub web UI (should be automated via `gh` for consistency).
- After Docker tests pass locally, push to branch and open/update PR #16 for final review.
