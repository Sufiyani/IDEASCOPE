// Shared API client: every screen calls the backend through this one Axios instance.
// - baseURL '/api': Vite (development) and Caddy (server) pass /api/* to the FastAPI app
// - adds the access token to every request
// - on 401 it refreshes the tokens once (POST /auth/refresh) and repeats the request;
//   if that fails the user is logged out (event 'auth:logout')
// - 403 'password_change_required' sends the user to the change-password page
import axios from 'axios';

const ACCESS = 'access_token';
const REFRESH = 'refresh_token';

const read = (key) => {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
};
const write = (key, value) => {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {
    /* storage blocked: the session lasts until the page is closed */
  }
};

export const tokens = {
  access: () => read(ACCESS),
  refresh: () => read(REFRESH),
  save({ access_token: access, refresh_token: refresh }) {
    write(ACCESS, access);
    write(REFRESH, refresh);
  },
  clear() {
    write(ACCESS, null);
    write(REFRESH, null);
  },
};

const client = axios.create({ baseURL: '/api' });

client.interceptors.request.use((config) => {
  const token = tokens.access();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// one refresh at a time: requests that fail together wait for the same refresh
let refreshing = null;

function refreshTokens() {
  const refresh = tokens.refresh();
  if (!refresh) return Promise.reject(new Error('no refresh token'));
  if (!refreshing) {
    refreshing = axios
      .post('/api/auth/refresh', { refresh_token: refresh })
      .then((response) => {
        tokens.save(response.data);
        return response.data.access_token;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

const isAuthCall = (url = '') => /\/auth\/(login|refresh)$/.test(url);

client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const { config, response } = error;
    if (!response || !config) return Promise.reject(error);

    if (response.status === 401 && !config._retried && !isAuthCall(config.url)) {
      config._retried = true;
      try {
        const access = await refreshTokens();
        config.headers.Authorization = `Bearer ${access}`;
        return client(config);
      } catch {
        tokens.clear();
        window.dispatchEvent(new Event('auth:logout'));
      }
    }
    if (response.status === 403 && response.data?.detail === 'password_change_required') {
      window.dispatchEvent(new Event('auth:password-change'));
    }
    return Promise.reject(error);
  },
);

/** Short error code from an API error, e.g. 'invalid_credentials' or 'http_500'. */
export function errorCode(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return 'validation_error';
  return error?.response ? `http_${error.response.status}` : 'network';
}

export default client;
