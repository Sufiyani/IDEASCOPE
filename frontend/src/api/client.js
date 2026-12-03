// Temporary minimal API client so Member 1's screens can be built and tested.
// Member 2 (Sufiyan) owns this file: replace it with the full client
// (token refresh on 401, redirect to login). Keep the default export and baseURL '/api'.
import axios from 'axios';

const client = axios.create({ baseURL: '/api' });

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export default client;
