# M3 API Endpoints Documentation
**Owner:** Sarmad Arshad  
**Module:** Ingestion, Proposals, Quotas, Settings

---

## Authentication

All endpoints (except health check) require JWT access token in `Authorization` header:
```
Authorization: Bearer <access_token>
```

Role-based access is enforced on all endpoints.

---

## 1. Past Projects (Abstracts) - `/abstracts`

### 1.1 Create Past Project
**POST** `/abstracts`  
**Access:** Admin only

**Request Body:**
```json
{
  "raw_title": "Smart Traffic Management System",
  "raw_abstract": "An AI-based system that optimizes traffic flow using real-time data...",
  "year": 2023,
  "category_id": 5,
  "sdg_numbers": [3, 11, 13]
}
```

**Response:** `201 Created`
```json
{
  "id": 123,
  "raw_title": "Smart Traffic Management System",
  "raw_abstract": "An AI-based system...",
  "year": 2023,
  "category_id": 5,
  "sdg_numbers": [3, 11, 13],
  "import_batch_id": null,
  "created_at": "2024-01-27T10:30:00Z",
  "updated_at": "2024-01-27T10:30:00Z"
}
```

**Notes:**
- Queues a `process_abstract` background job for AI extraction
- Returns immediately; client should poll job status

---

### 1.2 List Past Projects
**GET** `/abstracts?page=1&page_size=20&year=2023&category_id=5&search=traffic`  
**Access:** Admin only

**Query Parameters:**
- `page` (optional, default: 1) - Page number
- `page_size` (optional, default: 20, max: 100) - Items per page
- `year` (optional) - Filter by year
- `category_id` (optional) - Filter by category
- `search` (optional) - Search in title and abstract

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 123,
      "raw_title": "Smart Traffic Management System",
      "year": 2023,
      "category_id": 5,
      "created_at": "2024-01-27T10:30:00Z"
    }
  ],
  "total": 150,
  "page": 1,
  "page_size": 20
}
```

---

### 1.3 Get Past Project
**GET** `/abstracts/{id}`  
**Access:** Admin only

**Response:** `200 OK`
```json
{
  "id": 123,
  "raw_title": "Smart Traffic Management System",
  "raw_abstract": "An AI-based system...",
  "year": 2023,
  "category_id": 5,
  "sdg_numbers": [3, 11, 13],
  "import_batch_id": null,
  "created_at": "2024-01-27T10:30:00Z",
  "updated_at": "2024-01-27T10:30:00Z"
}
```

---

### 1.4 Update Past Project
**PATCH** `/abstracts/{id}`  
**Access:** Admin only

**Request Body:** (all fields optional)
```json
{
  "raw_title": "Updated Title",
  "raw_abstract": "Updated abstract...",
  "year": 2024,
  "category_id": 6,
  "sdg_numbers": [3, 11]
}
```

**Response:** `200 OK` (same format as GET)

---

### 1.5 Delete Past Project
**DELETE** `/abstracts/{id}`  
**Access:** Admin only

**Response:** `204 No Content`

---

### 1.6 Reprocess Past Project
**POST** `/abstracts/{id}/reprocess`  
**Access:** Admin only

**Response:** `202 Accepted`
```json
{
  "message": "Reprocessing queued"
}
```

**Notes:**
- Queues a new `process_abstract` job
- Useful after fixing data issues or updating AI models

---

### 1.7 Import from Excel/CSV
**POST** `/abstracts/import`  
**Access:** Admin only  
**Content-Type:** `multipart/form-data`

**Request:**
```
file: <Excel or CSV file>
```

**Response:** `200 OK`
```json
{
  "id": 45,
  "filename": "past_projects_2023.xlsx",
  "status": "done",
  "total_rows": 150,
  "inserted": 142,
  "duplicates": 5,
  "failed": 3,
  "error": "Row 15: Invalid year value",
  "imported_by": 1,
  "created_at": "2024-01-27T10:00:00Z",
  "finished_at": "2024-01-27T10:02:30Z"
}
```

**Supported Formats:**
- `.xlsx`, `.xls`, `.csv`

**Column Mapping (Configurable):**
- Title (required)
- Abstract (required)
- Year (required)
- Category (optional)
- SDGs (optional)

---

### 1.8 Get Import Batch Status
**GET** `/abstracts/import/{batch_id}`  
**Access:** Admin only

**Response:** `200 OK` (same format as import response)

---

## 2. Proposals - `/proposals`

### 2.1 Create Proposal
**POST** `/proposals`  
**Access:** Student (must be in a group)

**Request Body:**
```json
{
  "title": "AI-Powered Health Monitoring App",
  "description": "A mobile application that uses ML to predict health issues...",
  "objectives": [
    "Develop real-time health monitoring",
    "Implement predictive analytics",
    "Create user-friendly interface"
  ],
  "features": [
    "Heart rate monitoring",
    "AI-based predictions",
    "Emergency alerts"
  ]
}
```

**Response:** `201 Created`
```json
{
  "id": 67,
  "group_id": 12,
  "title": "AI-Powered Health Monitoring App",
  "description": "A mobile application...",
  "objectives": ["Develop real-time...", "Implement predictive..."],
  "features": ["Heart rate...", "AI-based..."],
  "status": "draft",
  "documents": [],
  "created_at": "2024-01-27T11:00:00Z",
  "updated_at": "2024-01-27T11:00:00Z",
  "analyzed_at": null
}
```

---

### 2.2 List Proposals
**GET** `/proposals?page=1&page_size=20`  
**Access:** Student (own group only), Admin (all)

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 67,
      "group_id": 12,
      "title": "AI-Powered Health Monitoring App",
      "status": "draft",
      "created_at": "2024-01-27T11:00:00Z"
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 20
}
```

---

### 2.3 Get Proposal
**GET** `/proposals/{id}`  
**Access:** Student (own group), Admin (any)

**Response:** `200 OK` (same format as create response)

---

### 2.4 Update Proposal
**PATCH** `/proposals/{id}`  
**Access:** Student (own group), Admin (any)

**Request Body:** (all fields optional)
```json
{
  "title": "Updated Title",
  "description": "Updated description",
  "objectives": ["New objective 1"],
  "features": ["New feature 1"]
}
```

**Response:** `200 OK` (same format as GET)

---

### 2.5 Upload Document
**POST** `/proposals/{id}/documents`  
**Access:** Student (own group), Admin (any)  
**Content-Type:** `multipart/form-data`

**Request:**
```
file: <PDF, DOCX, or TXT file>
```

**Response:** `201 Created`
```json
{
  "id": 89,
  "filename": "project_proposal.pdf",
  "file_size": 524288,
  "mime_type": "application/pdf",
  "uploaded_at": "2024-01-27T11:15:00Z",
  "extraction_error": null
}
```

**Validation:**
- Max size: 10 MB (configurable)
- Allowed types: PDF, DOCX, TXT
- Checks both extension and MIME type

---

### 2.6 Analyze Proposal
**POST** `/proposals/{id}/analyze`  
**Access:** Student (own group), Admin (any)

**Response:** `202 Accepted`
```json
{
  "message": "Analysis queued"
}
```

**Notes:**
- Queues `analyze_proposal` background job
- Updates proposal status to "analyzing"
- Client should poll job status or proposal status

---

### 2.7 Confirm Final Scope
**POST** `/proposals/{id}/final-scope`  
**Access:** Student (own group only)

**Request Body:**
```json
{
  "final_title": "AI-Powered Health Monitoring Mobile App",
  "final_objectives": [
    "Develop real-time health monitoring system",
    "Implement ML-based predictive analytics"
  ],
  "final_features": [
    "Heart rate and blood pressure monitoring",
    "AI-based health predictions",
    "Emergency alert system"
  ],
  "category_id": 8,
  "sdg_numbers": [3, 9],
  "year": 2024
}
```

**Response:** `201 Created`
```json
{
  "id": 45,
  "proposal_id": 67,
  "final_title": "AI-Powered Health Monitoring Mobile App",
  "final_objectives": ["Develop real-time...", "Implement ML-based..."],
  "final_features": ["Heart rate...", "AI-based...", "Emergency..."],
  "category_id": 8,
  "sdg_numbers": [3, 9],
  "year": 2024,
  "confirmed_at": "2024-01-27T12:00:00Z"
}
```

**Errors:**
- `400 already_finalized` - Final scope already confirmed
- `400 quota_full` - Category quota is full for this year
- `400 quota_not_configured` - No quota set for category/year

**Notes:**
- Increments quota usage for category/year
- Updates proposal status to "finalized"
- Cannot be undone (contact admin to reset)

---

### 2.8 Get Final Scope
**GET** `/proposals/{id}/final-scope`  
**Access:** Student (own group), Admin (any)

**Response:** `200 OK` (same format as confirm response)

---

## 3. Quotas - `/quotas`

### 3.1 List Quotas for Year
**GET** `/quotas?year=2024`  
**Access:** Admin only

**Response:** `200 OK`
```json
{
  "year": 2024,
  "quotas": [
    {
      "year": 2024,
      "category_id": 1,
      "max_projects": 15,
      "used": 8,
      "available": 7
    },
    {
      "year": 2024,
      "category_id": 2,
      "max_projects": 20,
      "used": 20,
      "available": 0
    }
  ]
}
```

---

### 3.2 Set Quota
**PUT** `/quotas/{year}`  
**Access:** Admin only

**Request Body:**
```json
{
  "category_id": 1,
  "max_projects": 20
}
```

**Response:** `200 OK`
```json
{
  "year": 2024,
  "category_id": 1,
  "max_projects": 20,
  "used": 8,
  "available": 12
}
```

**Notes:**
- Creates if not exists, updates if exists
- Does not reset `used` count

---

### 3.3 Get Quota Status
**GET** `/quotas/status?year=2024&category_id=1`  
**Access:** Any authenticated user

**Response:** `200 OK`
```json
{
  "year": 2024,
  "category_id": 1,
  "category_name": "Web Development",
  "max_projects": 20,
  "used": 8,
  "available": 12,
  "is_full": false
}
```

**Use Case:**
- Students check quota before confirming final scope
- Shows category name for display

---

## 4. Settings - `/settings`

### 4.1 List All Settings
**GET** `/settings`  
**Access:** Admin only

**Response:** `200 OK`
```json
{
  "settings": [
    {
      "key": "dedupe_threshold",
      "value": "85",
      "description": "Duplicate detection similarity threshold (0-100)",
      "updated_at": "2024-01-27T09:00:00Z"
    },
    {
      "key": "max_group_size",
      "value": "4",
      "description": "Maximum members per group",
      "updated_at": "2024-01-20T14:30:00Z"
    }
  ]
}
```

---

### 4.2 Update Setting
**PUT** `/settings/{key}`  
**Access:** Admin only

**Request Body:**
```json
{
  "value": "90",
  "description": "Updated description (optional)"
}
```

**Response:** `200 OK`
```json
{
  "key": "dedupe_threshold",
  "value": "90",
  "description": "Duplicate detection similarity threshold (0-100)",
  "updated_at": "2024-01-27T13:45:00Z"
}
```

**Notes:**
- Creates if key doesn't exist
- Updates value and optionally description if exists

---

## Common Error Responses

### 400 Bad Request
```json
{
  "detail": "invalid_job_type"
}
```

### 401 Unauthorized
```json
{
  "detail": "invalid_token"
}
```

### 403 Forbidden
```json
{
  "detail": "forbidden"
}
```

### 404 Not Found
```json
{
  "detail": "past_project_not_found"
}
```

### 500 Internal Server Error
```json
{
  "detail": "import_failed"
}
```

---

## Background Job Integration

### Job Status Polling
After queuing a background job, poll:

**GET** `/jobs/{job_id}`  
**Access:** Job creator or admin

**Response:**
```json
{
  "id": 456,
  "type": "analyze_proposal",
  "target_id": 67,
  "status": "done",
  "progress": 100,
  "attempts": 1,
  "error": null,
  "result": {
    "analysis_id": 123,
    "matches_count": 8,
    "suggestions_count": 12
  },
  "created_by": 42,
  "created_at": "2024-01-27T11:30:00Z",
  "started_at": "2024-01-27T11:30:05Z",
  "finished_at": "2024-01-27T11:32:15Z"
}
```

**Job Statuses:**
- `queued` - Waiting to be processed
- `running` - Currently processing
- `done` - Completed successfully
- `failed` - Failed (see `error` field)

---

## Rate Limits & Constraints

- **File Upload:** 10 MB max (configurable)
- **Page Size:** Max 100 items per page
- **Search Query:** Max 200 characters
- **Proposal Title:** Max 500 characters
- **Year Range:** 2000-2100
- **Category IDs:** 1-12
- **SDG Numbers:** 1-17

---

## Frontend Integration Guide

### 1. Axios Client Setup
```javascript
// src/api/client.js
import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add token to all requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;
```

### 2. API Modules

#### `src/api/abstracts.js`
```javascript
import api from './client';

export const abstractsAPI = {
  list: (params) => api.get('/abstracts', { params }),
  get: (id) => api.get(`/abstracts/${id}`),
  create: (data) => api.post('/abstracts', data),
  update: (id, data) => api.patch(`/abstracts/${id}`, data),
  delete: (id) => api.delete(`/abstracts/${id}`),
  reprocess: (id) => api.post(`/abstracts/${id}/reprocess`),
  import: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/abstracts/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  getImportBatch: (batchId) => api.get(`/abstracts/import/${batchId}`),
};
```

#### `src/api/proposals.js`
```javascript
import api from './client';

export const proposalsAPI = {
  list: (params) => api.get('/proposals', { params }),
  get: (id) => api.get(`/proposals/${id}`),
  create: (data) => api.post('/proposals', data),
  update: (id, data) => api.patch(`/proposals/${id}`, data),
  uploadDocument: (id, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/proposals/${id}/documents`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  analyze: (id) => api.post(`/proposals/${id}/analyze`),
  confirmFinalScope: (id, data) => api.post(`/proposals/${id}/final-scope`, data),
  getFinalScope: (id) => api.get(`/proposals/${id}/final-scope`),
};
```

#### `src/api/quotas.js`
```javascript
import api from './client';

export const quotasAPI = {
  list: (year) => api.get('/quotas', { params: { year } }),
  set: (year, data) => api.put(`/quotas/${year}`, data),
  getStatus: (year, categoryId) => 
    api.get('/quotas/status', { params: { year, category_id: categoryId } }),
};
```

#### `src/api/settings.js`
```javascript
import api from './client';

export const settingsAPI = {
  list: () => api.get('/settings'),
  update: (key, data) => api.put(`/settings/${key}`, data),
};
```

---

**Last Updated:** January 27, 2025  
**Version:** 1.0.0  
**Status:** Ready for Integration
