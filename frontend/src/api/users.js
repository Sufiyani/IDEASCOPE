// User accounts (admin only; backend/app/routers/users.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/** { items, total, page, page_size }. params: role, is_active, q, page, page_size */
export const listUsers = (params) => data(client.get('/users', { params }));
/** Returns { user, temporary_password }. */
export const createUser = (body) => data(client.post('/users', body));
export const updateUser = (id, body) => data(client.patch(`/users/${id}`, body));
/** Returns { temporary_password }. */
export const resetPassword = (id) => data(client.post(`/users/${id}/reset-password`));
/** Main admin only. */
export const setUserActive = (id, isActive) =>
  data(client.patch(`/users/${id}/status`, { is_active: isActive }));
