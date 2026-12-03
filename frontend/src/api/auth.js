// Login, current user, password change and logout (backend/app/routers/auth.py).
import client, { tokens } from './client';

const data = (request) => request.then((r) => r.data);

/** Returns { access_token, refresh_token, must_change_password, user } and stores the tokens. */
export async function login(username, password) {
  const result = await data(client.post('/auth/login', { username, password }));
  tokens.save(result);
  return result;
}

export const getMe = () => data(client.get('/auth/me'));

/** The backend revokes all old tokens and returns a new pair, which is stored. */
export async function changePassword(currentPassword, newPassword) {
  const result = await data(
    client.post('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    }),
  );
  tokens.save(result);
  return result;
}

export async function logout() {
  const refresh = tokens.refresh();
  try {
    if (refresh) await client.post('/auth/logout', { refresh_token: refresh });
  } finally {
    tokens.clear();
  }
}
