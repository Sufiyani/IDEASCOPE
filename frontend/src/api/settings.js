// System settings (read: any user; change: admin; backend/app/routers/settings.py).
import client from './client';

const data = (request) => request.then((r) => r.data);

export const listSettings = () => data(client.get('/settings'));
export const updateSetting = (key, value, description) =>
  data(client.put(`/settings/${key}`, { value, description }));

/** The value of one setting, or the fallback. */
export async function getSettingValue(key, fallback) {
  try {
    const found = (await listSettings()).find((s) => s.key === key);
    return found ? found.value : fallback;
  } catch {
    return fallback;
  }
}
