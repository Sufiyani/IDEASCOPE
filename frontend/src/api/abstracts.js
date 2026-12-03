// Past projects (knowledge base) and Excel import (backend/app/routers/abstracts.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/** params: batch, status_filter, needs_review, q, skip, limit */
export const listPastProjects = (params) => data(client.get('/abstracts', { params }));
export const getPastProject = (id) => data(client.get(`/abstracts/${id}`));
/** A changed title or abstract makes the AI process the project again. */
export const updatePastProject = (id, body) => data(client.patch(`/abstracts/${id}`, body));
export const deletePastProject = (id) => client.delete(`/abstracts/${id}`);
export const reprocessPastProject = (id) => data(client.post(`/abstracts/${id}/reprocess`));

/** [{ batch, total, completed, in_progress, failed, needs_review, hidden }] */
export const listBatches = () => data(client.get('/abstracts/batches'));
export const setBatchHidden = (batch, hidden) =>
  data(client.post(`/abstracts/batches/${batch}/visibility`, { hidden }));
export const deleteBatch = (batch) =>
  data(client.delete(`/abstracts/batches/${batch}`, { params: { confirm: batch } }));

/** Upload an abstracts Excel for a batch (e.g. 2023F). Returns the import record. */
export function importExcel(file, batch) {
  const form = new FormData();
  form.append('file', file);
  form.append('batch', batch);
  return data(client.post('/abstracts/import', form));
}
export const getImport = (id) => data(client.get(`/abstracts/import/${id}`));
