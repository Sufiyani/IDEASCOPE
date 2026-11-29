# M3 Final Audit Report

**Date**: Current audit  
**Task**: Verify which fixes are complete and what still needs work for PR #16

---

## SECTION 1: WHAT'S ALREADY FIXED ✅

### 1. Excel Import Endpoint (routers/abstracts.py)
- ✅ POST /import returns 202 (not 501)
- ✅ Requires admin via `require_admin` dependency
- ✅ Accepts file + batch form field
- ✅ Saves file, creates ImportBatch(status='queued'), enqueues 'import_file' job
- ✅ Returns ImportBatchResponse with correct fields

### 2. Excel Import Module (excel_import.py)
- ✅ Imports fixed: uses `past_project_sdgs` table object (not non-existent PastProjectSDG class)
- ✅ Column mapping correct: ID, Project Title, Project Category (→project_type, not FK), Project Related to SDG, Project Abstract
- ✅ No Year column logic (batch from form field, not Excel)
- ✅ Status fields renamed: 'completed' (not 'done'), created_count, duplicate_count, failed_count (not 'inserted'/'duplicates')
- ✅ For each new project, calls `enqueue_job(db, 'process_abstract', proj.id, created_by=actor_id)`

### 3. Worker Implementation (worker/tasks.py)
- ✅ handle_import_file(db, job) exists and implements full workflow
- ✅ handle_process_abstract(db, job) exists as placeholder
- ✅ handle_analyze_proposal(db, job) exists as placeholder

### 4. Worker Registry (worker/registry.py)
- ✅ Maps 'import_file' → handle_import_file from app.worker.tasks
- ✅ Maps 'process_abstract' and 'analyze_proposal' to their handlers

### 5. Models
- ✅ app/models/quota.py: Correct new schema (year, kind, category_id, sdg_number, max_count)
- ✅ app/models/final_scope.py: Has ALL columns (version, is_current, objectives, confirmed_by)
- ✅ app/models/import_batch.py: Correct (created_count, duplicate_count, failed_count field names)
- ✅ app/models/past_project.py: batch field exists, status field exists

### 6. Migrations
- ✅ 0005_quotas_redesign.py: Drops old, creates new, seeds year=2025 for all categories/SDGs
- ✅ 0006_final_scopes_columns.py: Adds version, is_current, objectives, confirmed_by

### 7. Services
- ✅ proposal_service.trigger_analysis() now calls `enqueue_job(self.db, 'analyze_proposal', proposal.id, created_by=user_id)`

### 8. Tests
- ✅ tests/api/test_abstracts_import.py: Comprehensive tests for admin-only, batch field, file formats, success, status retrieval

---

## SECTION 2: WHAT'S STILL BROKEN 🔴

### Critical Issue: Batch Label Not Propagated

**Location**: d:\IDEASCOPE FYP\backend\app\ingestion\excel_import.py, line ~186

**Current code**:
```python
proj = PastProject(
    import_batch_id=batch_id,
    title=title,
    abstract=abstract,
    project_type=project_type,
    content_hash=content_hash,
    batch="",  # Will be set by endpoint from form
)
```

**Problem**: The batch label is set to empty string with a comment claiming it "will be set by endpoint from form". This never happens. The import_excel_file() function does NOT receive the batch label as a parameter, only batch_id. So batch should be populated inside the import logic.

**Flow chain analysis**:
1. routers/abstracts.py receives batch from form field (e.g. "2022F") ✅
2. routers/abstracts.py creates ImportBatch(batch=batch) ✅  → batch label IS stored in import_batches table
3. routers/abstracts.py enqueues job and stores batch.id ✅
4. worker/tasks.py fetch ImportBatch by batch_id ✅
5. worker/tasks.py calls import_excel_file(db, file_path, batch_id, job.created_by or 0) ❌ **Missing batch label parameter**
6. excel_import.py _process_row creates PastProject(batch="") ❌ **Should use the batch label**

**Solution**: 
- import_excel_file() needs to fetch the batch label from the ImportBatch record using batch_id
- OR: import_excel_file() signature should be changed to accept batch_label as a parameter

**Recommended fix**: Fetch it inside import_excel_file from the existing batch record since we already fetch it. So no signature change needed—just grab batch.batch and use it.

---

### Minor Issue: Root Markdown Files Duplicate

**Location**: d:\IDEASCOPE FYP\ (root)

**Files**:
- d:\IDEASCOPE FYP\M1_REVIEW_COMPLETE.md (duplicate of d:\IDEASCOPE FYP\docs\m3\M1_REVIEW_COMPLETE.md)
- d:\IDEASCOPE FYP\QUOTA_TESTS_FIX.md (duplicate of d:\IDEASCOPE FYP\docs\m3\QUOTA_TESTS_FIX.md)

**Problem**: Root copies should be deleted; docs/m3/ is the correct location.

---

### Minor Issue: Ruff Formatting

**Location**: d:\IDEASCOPE FYP\backend

**Problem**: User reports 3 files with formatting issues. Need to run ruff and fix.

---

### Minor Issue: GitHub PRs Not Closed

**Location**: GitHub repository

**PRs to close**: #11, #12, #13, #14, #15 (superseded by #16)

---

## SECTION 3: VERIFICATION CHECKLIST

- [ ] Can import excel_import without errors: `python -c "from app.ingestion.excel_import import import_excel_file; print('OK')"`
- [ ] Can import worker tasks without errors: `python -c "from app.worker.tasks import handle_import_file; print('OK')"`
- [ ] Can get registry handler: `python -c "from app.worker.registry import get_handler; h = get_handler('import_file'); assert h is not None; print('OK')"`
- [ ] Ruff check passes: `cd backend && python -m ruff check . && echo 'OK'`
- [ ] Tests pass: `cd backend && python -m pytest tests/api/test_abstracts_import.py -v` (should pass all)
- [ ] Docker full test suite passes: `cd d:\IDEASCOPE FYP && docker compose up -d && docker compose exec backend python -m pytest tests/ -v` (should pass ~151+ tests)
- [ ] Manual smoke test: Admin login → POST /abstracts/import with batch="2024F" → GET /abstracts → projects appear

---

## RECOMMENDATION

The batch propagation issue is CRITICAL for correctness, even though it may not break tests if tests don't verify that proj.batch matches the input batch. Fix it before merging PR #16.

Ruff formatting and PR closing are hygiene issues but should also be addressed before merge.
