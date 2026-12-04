// Student groups (backend/app/routers/groups.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

/** The student's own group, or rejects with 404 'no_group'. */
export const getMyGroup = () => data(client.get('/groups/me'));
export const createGroup = (name) => data(client.post('/groups', { name }));
/** Only the group leader (or an admin) adds a member, by roll number. */
export const addMember = (groupId, rollNo) =>
  data(client.post(`/groups/${groupId}/members`, { roll_no: rollNo }));
export const removeMember = (groupId, userId) =>
  client.delete(`/groups/${groupId}/members/${userId}`);

/** Admin: all groups, { items, total }. */
export const listGroups = (params) => data(client.get('/groups', { params }));
/** One group with its members (members of the group and admins). */
export const getGroup = (id) => data(client.get(`/groups/${id}`));
