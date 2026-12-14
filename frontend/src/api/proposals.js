// Student proposals (backend/app/routers/proposals.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

export const listProposals = (groupId) =>
  data(client.get('/proposals', { params: groupId ? { group_id: groupId } : {} }));
export const getProposal = (id) => data(client.get(`/proposals/${id}`));
export const createProposal = (body) => data(client.post('/proposals', body));
export const updateProposal = (id, body) => data(client.patch(`/proposals/${id}`, body));
export const analyzeProposal = (id) => data(client.post(`/proposals/${id}/analyze`));
export const getFinalScope = (id) => data(client.get(`/proposals/${id}/final-scope`));
export const confirmFinalScope = (id, body) =>
  data(client.post(`/proposals/${id}/final-scope`, body));

/** Upload the idea document (PDF/DOCX/TXT). Returns { document, extracted_words, proposal_status }. */
export function uploadIdeaFile(id, file) {
  const form = new FormData();
  form.append('file', file);
  return data(client.post(`/proposals/${id}/documents`, form));
}

/** Uploaded idea files / reports of a proposal, newest first. */
export const listIdeaFiles = (id) =>
  data(client.get(`/proposals/${id}/documents`)).then((docs) =>
    docs.filter((d) => d.type === 'idea_file'),
  );

/** Admin: every proposal, filtered (year, status_filter, group_id). */
export const listAllProposals = (params) => data(client.get('/proposals', { params }));

/** Submit the newest generated version to the committee. */
export const submitProposal = (id) => data(client.post(`/proposals/${id}/submit`));
/** The committee's current decision, or rejects with 404 'no_decision'. */
export const getDecision = (id) => data(client.get(`/proposals/${id}/decision`));
