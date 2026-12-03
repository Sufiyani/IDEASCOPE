// Student groups (backend/app/routers/groups.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/** The student's own group, or rejects with 404 'no_group'. */
export const getMyGroup = () => data(client.get('/groups/me'));
export const createGroup = (name) => data(client.post('/groups', { name }));
export const addMember = (groupId, userId) =>
  data(client.post(`/groups/${groupId}/members`, userId ? { user_id: userId } : {}));
export const removeMember = (groupId, userId) =>
  client.delete(`/groups/${groupId}/members/${userId}`);
