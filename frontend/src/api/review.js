// Committee review (admin): queue, decision, correction, history (backend/app/routers/review.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/** Submitted and decided proposals. params: status_filter, year */
export const getReviewQueue = (params) => data(client.get('/review/queue', { params }));
export const recordDecision = (id, body) =>
  data(client.post(`/review/proposals/${id}/decision`, body));
/** body also needs `reason`. */
export const correctDecision = (id, body) =>
  data(client.patch(`/review/proposals/${id}/decision`, body));
export const getDecisionHistory = (id) => data(client.get(`/review/proposals/${id}/decisions`));
