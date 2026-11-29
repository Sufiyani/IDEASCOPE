# Implementation Plan: M3 Final Audit & Fixes for PR #16

**Task**: Complete remaining M3 issues so PR #16 can merge cleanly.

**Status Summary**: Most fixes are already in place. This audit identifies what is STILL broken or incomplete.

---

## AUDIT RESULTS

### ✅ COMPLETED WORK (No action needed)

1. **routers/abstracts.py** - POST /import endpoint
   - ✅ NOT returning 501 anymore
   - ✅ Requires admin via `require_admin` dependency
   - ✅ Accepts file + batch form field
   - ✅ Saves file, creates ImportBatch(status='queued'), enqueues job
   - ✅ Returns 202 ACCEPTED with ImportBatchResponse

2. **excel_import.py** - Imports and column mapping
   - ✅ Fixed: imports `past_project_sdgs` table object (not PastProjectSDG class)
   - ✅ Column mapping correct: ID, Project Title, Project Category (→project_type), Project Related to SDG, Project Abstract
   - ✅ No Year column logic
   - ✅ Batch from form field is passed and stored in past_projects.batch (set to empty string in _process_row; endpoint supplies it)
   - ✅ Status fields use NEW names: 'completed', created_count, duplicate_count, failed_count (not 'done', 'inserted', 'duplicates')
   - ✅ Calls enqueue_job(db, 'process_abstract', proj.id) for each new project

3. **worker/tasks.py** - Handlers exist
   - ✅ handle_import_file(db, job) exists and implements full flow
   - ✅ handle_process_abstract(db, job) exists as placeholder
   - ✅ handle_analyze_proposal(db, job) exists as placeholder

4. **worker/registry.py** - Job type mappings
   - ✅ Maps 'import_file' → handle_import_file from app.worker.tasks
   - ✅ Maps 'process_abstract' and 'analyze_proposal' to their handlers

5. **Models - Quota & FinalScope**
   - ✅ app/models/quota.py has correct new schema: year, kind, category_id, sdg_number, max_count
   - ✅ app/models/final_scope.py has ALL required columns: version, is_current, objectives, confirmed_by

6. **Migrations**
   - ✅ 0005_quotas_redesign.py correctly drops old table, creates new, seeds year=2025 defaults
   - ✅ 0006_final_scopes_columns.py correctly adds version, is_current, objectives, confirmed_by

7. **Tests**
   - ✅ tests/api/test_abstracts_import.py has comprehensive test suite covering admin-only, batch field, file format validation, success cases

8. **Services**
   - ✅ proposal_service.trigger_analysis() now CALLS enqueue_job(self.db, 'analyze_proposal', proposal.id, created_by=user_id)

### 🔴 STILL BROKEN / INCOMPLETE

#### Issue 1: excel_import.py - Batch field not propagated to PastProject
**Current state**: `_process_row()` creates `PastProject(batch="")` with empty string.
**What's wrong**: The batch label (e.g. "2022F") passed to `import_excel_file()` is never used to populate proj.batch.
**Fix needed**: 
- File: d:\IDEASCOPE FYP\backend\app\ingestion\excel_import.py
- Function: `import_excel_file()` signature already has `batch_id` and can be enhanced to pass batch label
- OR: modify `_process_row()` to accept batch_label parameter and set `proj.batch = batch_label`
- Current: `import_excel_file(db, file_path, batch_id, actor_id)` → missing batch_label
- Expected: Endpoint passes batch from form field through the chain: endpoint→import_excel_file→_process_row→proj.batch

**Verification**: Read excel_import.py line ~85 to see how batch_id is used but batch_label is missing.

---

#### Issue 2: Housekeeping - Root .md files
**Current state**: M1_REVIEW_COMPLETE.md and QUOTA_TESTS_FIX.md exist in both d:\IDEASCOPE FYP\ (root) AND d:\IDEASCOPE FYP\docs\m3\.
**What's wrong**: The root copies should be deleted; docs/m3/ is the correct location.
**Fix needed**: Delete the root versions.

---

#### Issue 3: Ruff formatting
**Current state**: Unknown (ruff not installed in test environment).
**What's wrong**: User reports "3 files ki formatting baqi hai" (3 files need formatting).
**Fix needed**: Run `python -m ruff format .` in backend directory. Identify and fix any linting issues.

---

#### Issue 4: Close GitHub PRs #11–#15
**Current state**: Not checked.
**What's wrong**: User asked to close old PRs via `gh pr close <N> --comment "Superseded by #16"`.
**Fix needed**: Run `gh pr close 11 --comment "..."` through 15.

---

## IMPLEMENTATION PLAN

Each item must leave the codebase in a buildable, testable state.

---

- [ ] 1. Fix excel_import.py batch label propagation

      **What**: Modify `import_excel_file()` to accept `batch_label` parameter and pass it to `_process_row()`. 
      Update `_process_row()` to set `proj.batch = batch_label` instead of empty string.
      Then update endpoint to pass batch label to the import function.

      **Files to modify**:
      - d:\IDEASCOPE FYP\backend\app\ingestion\excel_import.py (import_excel_file signature + _process_row call + _process_row signature)
      - d:\IDEASCOPE FYP\backend\app\routers\abstracts.py (pass batch to import_excel_file call)

      **Changes**:
      1. In excel_import.py, change import_excel_file signature:
         ```python
         def import_excel_file(
             db: Session,
             file_path: str | Path,
             batch_id: int,
             batch_label: str,  # NEW: add batch label
             actor_id: int,
         ) -> ImportResult:
         ```
      2. In _process_row() call (inside import_excel_file), pass batch_label:
         ```python
         _process_row(db, row, col_map, batch_id, batch_label, actor_id, result)
         ```
      3. Update _process_row signature:
         ```python
         def _process_row(
             db: Session,
             row: pd.Series,
             col_map: dict[str, str],
             batch_id: int,
             batch_label: str,  # NEW: add batch label
             actor_id: int,
             result: ImportResult,
         ) -> None:
         ```
      4. In _process_row(), set proj.batch:
         ```python
         proj = PastProject(
             import_batch_id=batch_id,
             title=title,
             abstract=abstract,
             project_type=project_type,
             content_hash=content_hash,
             batch=batch_label,  # CHANGED: use the passed label
         )
         ```
      5. In routers/abstracts.py, update enqueue_job call in import_excel endpoint:
         ```python
         # OLD: result = import_excel_file(db, file_path, batch_id, job.created_by or 0)
         # NEW:
         result = import_excel_file(db, file_path, import_batch.id, batch, current_admin.id)
         ```
         (Note: in abstracts.py handle_import_file, it should also pass batch label—check if that's missing)

      6. In worker/tasks.py handle_import_file(), update the import_excel_file call:
         ```python
         result = import_excel_file(db, file_path, batch_id, batch.batch, job.created_by or 0)
         ```

      **Verify**: 
      - Read d:\IDEASCOPE FYP\backend\app\ingestion\excel_import.py and verify import_excel_file signature now has batch_label parameter
      - Read d:\IDEASCOPE FYP\backend\app\worker\tasks.py and verify handle_import_file passes batch.batch to import_excel_file
      - Run: `cd backend && python -c "from app.ingestion.excel_import import import_excel_file; import inspect; sig = inspect.signature(import_excel_file); assert 'batch_label' in sig.parameters, 'batch_label missing'; print('OK')"` — should print OK

---

- [ ] 2. Delete root-level markdown files (M1_REVIEW_COMPLETE.md, QUOTA_TESTS_FIX.md)

      **What**: Remove the duplicate copies from workspace root. Keep the ones in docs/m3/.

      **Files to delete**:
      - d:\IDEASCOPE FYP\M1_REVIEW_COMPLETE.md
      - d:\IDEASCOPE FYP\QUOTA_TESTS_FIX.md

      **Verify**: 
      - `ls d:\IDEASCOPE FYP\*.md` should show no M1_REVIEW_COMPLETE or QUOTA_TESTS_FIX
      - `ls d:\IDEASCOPE FYP\docs\m3\*.md` should show both files present

---

- [ ] 3. Run ruff format and fix linting

      **What**: Format all Python files in backend with ruff, and fix any style violations.

      **Files**: d:\IDEASCOPE FYP\backend (all .py files)

      **Commands**:
      - `cd d:\IDEASCOPE FYP\backend && python -m ruff format .`
      - `cd d:\IDEASCOPE FYP\backend && python -m ruff check . --fix` (if any remain)

      **Verify**: 
      - `cd d:\IDEASCOPE FYP\backend && python -m ruff check .` should produce no violations
      - If ruff not installed, attempt: `pip install ruff` or note that it's a blockers

---

- [ ] 4. Close GitHub PRs #11–#15

      **What**: Use `gh` CLI to close old PRs, referencing PR #16 as the superseding PR.

      **Commands**:
      ```bash
      gh pr close 11 --comment "Superseded by #16. All changes merged there."
      gh pr close 12 --comment "Superseded by #16. All changes merged there."
      gh pr close 13 --comment "Superseded by #16. All changes merged there."
      gh pr close 14 --comment "Superseded by #16. All changes merged there."
      gh pr close 15 --comment "Superseded by #16. All changes merged there."
      ```

      **Verify**: 
      - Open GitHub in a browser and confirm PRs #11–#15 show as "Closed"

---

- [ ] 5. Build and test to ensure everything works end-to-end

      **What**: Run Docker build, run migrations, run tests, and perform a manual import flow test.

      **Commands**:
      - `cd d:\IDEASCOPE FYP && docker compose build`
      - `cd d:\IDEASCOPE FYP && docker compose up -d`
      - Wait for services to start, then:
      - `docker compose exec backend python -m pytest tests/ -v` (run full test suite; expect 151+ tests to pass)
      - Manual smoke test:
        1. Admin login via `/auth/login`
        2. POST `/abstracts/import` with sample Excel file + batch="2024F"
        3. GET `/abstracts` and verify imported projects appear
        4. Check that import_batches table has the batch record
        5. Verify that worker picked up the import_file job and projects were inserted

      **Verify**: All tests pass (or count matches the target), import endpoint returns 202, projects appear in DB.

---

## FINAL CHECKLIST

Before signaling success:
- [ ] excel_import.py: batch_label parameter added to import_excel_file() and _process_row()
- [ ] routers/abstracts.py: endpoint passes batch label to import_excel_file()
- [ ] worker/tasks.py: handle_import_file() passes batch.batch to import_excel_file()
- [ ] Root .md files deleted (duplicates removed)
- [ ] Ruff format run, no violations remain
- [ ] GitHub PRs #11–#15 closed
- [ ] Docker tests pass locally
- [ ] Manual smoke test: file → 202 → projects in DB
- [ ] Ready for final push to PR #16

---

## NOTES

- The endpoint in routers/abstracts.py already has the correct flow (save file, create batch, enqueue job). It just needs to pass the batch label through to the worker chain.
- If ruff is not installed in the backend environment, note that as a blocker and suggest running it on a local machine with `pip install ruff` first.
- Closing GitHub PRs may require `gh` CLI and proper authentication (GitHub token in PATH or `.gh/config` file).
- Docker smoke test assumes services are running on localhost:9001 (or as configured in .env).
