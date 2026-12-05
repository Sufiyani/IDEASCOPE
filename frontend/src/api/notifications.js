// Notifications, Project Record and audit log (backend/app/routers/notifications.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/** { unread, items: [{ id, kind, title, body, link, read_at, created_at }] } */
export const getNotifications = () => data(client.get('/notifications'));
export const markRead = (id) => data(client.patch(`/notifications/${id}/read`));
export const markAllRead = () => data(client.post('/notifications/read-all'));
/** The approved scope saved at acceptance, or rejects with 404 'no_project_record'. */
export const getProjectRecord = (proposalId) =>
  data(client.get(`/proposals/${proposalId}/project-record`));
/** Admin: { total, page, page_size, items }. params: action (prefix), page, page_size */
export const getAuditLogs = (params) => data(client.get('/audit-logs', { params }));
