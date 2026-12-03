// Quotas (backend/app/routers/quotas.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/**
 * Used vs limit for all 12 categories and 17 SDGs, plus a groups summary.
 * Also the list of categories and SDGs (id/number and name) for the forms.
 */
export const getQuotaStatus = (year) =>
  data(client.get('/quotas/status', { params: year ? { year } : {} }));
export const listQuotas = (params) => data(client.get('/quotas', { params }));
export const createQuota = (body) => data(client.post('/quotas', body));
export const updateQuota = (id, maxCount) =>
  data(client.put(`/quotas/${id}`, { max_count: maxCount }));
