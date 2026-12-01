// Readiness Report, suggestions, proposal generation and admin review AI.
// Owner: Member 1 (Naqi). Matches backend/app/routers/reports.py.
//
// With VITE_USE_MOCKS=true (frontend/.env.local) every function returns the
// sample data in src/mocks/reports.js, so the screens work without a backend.
import client from './client';
import * as mock from '../mocks/reports';

// preview.html sets window.__IDEASCOPE_MOCKS__ so the preview always uses sample data
const USE_MOCKS =
  import.meta.env.VITE_USE_MOCKS === 'true' ||
  (typeof window !== 'undefined' && window.__IDEASCOPE_MOCKS__ === true);
const data = (request) => request.then((r) => r.data);

export function getReport(proposalId) {
  if (USE_MOCKS) return mock.getReport(proposalId);
  return data(client.get(`/proposals/${proposalId}/report`));
}

export function listSuggestions(proposalId) {
  if (USE_MOCKS) return mock.listSuggestions(proposalId);
  return data(client.get(`/proposals/${proposalId}/suggestions`));
}

/** status: 'accepted' | 'rejected' | 'modified' | 'pending'; modifiedText only for 'modified'. */
export function decideSuggestion(proposalId, suggestionId, status, modifiedText) {
  if (USE_MOCKS) return mock.decideSuggestion(proposalId, suggestionId, status, modifiedText);
  const body = { status, modified_text: status === 'modified' ? modifiedText : null };
  return data(client.patch(`/proposals/${proposalId}/suggestions/${suggestionId}`, body));
}

/** Starts the generate_proposal job; returns { job_id, status, proposal_id }. */
export function startGeneration(proposalId) {
  if (USE_MOCKS) return mock.startGeneration(proposalId);
  return data(client.post(`/proposals/${proposalId}/generate`));
}

/** Member 2's GET /jobs/{id}: status queued | running | done | failed, result, error. */
export function getJob(jobId) {
  if (USE_MOCKS) return mock.getJob(jobId);
  return data(client.get(`/jobs/${jobId}`));
}

/** Generated proposal versions (Member 3's GET /proposals/{id}/documents, Final part). */
export function listProposalVersions(proposalId) {
  if (USE_MOCKS) return mock.listProposalVersions(proposalId);
  return data(client.get(`/proposals/${proposalId}/documents`)).then((docs) =>
    docs.filter((d) => d.type === 'proposal'),
  );
}

/**
 * Downloads a generated file (Member 3's GET /documents/{id}/download). A plain link
 * would not send the login token, so the file is fetched with it and saved from memory.
 * Returns false in mock mode (there is no file to download).
 */
export async function downloadDocument(documentId, fileName) {
  if (USE_MOCKS) return false;
  const response = await client.get(`/documents/${documentId}/download`, { responseType: 'blob' });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
  return true;
}

export function getReviewAI(proposalId) {
  if (USE_MOCKS) return mock.getReviewAI(proposalId);
  return data(client.get(`/review/proposals/${proposalId}/ai`));
}

/** Turns an API error into a short code, e.g. 'analysis_running', 'suggestions_locked'. */
export function errorCode(error) {
  return (
    error?.response?.data?.detail || (error?.response ? `http_${error.response.status}` : 'network')
  );
}
