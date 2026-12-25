import axios from 'axios';

function apiOrigin() {
  const url = new URL(process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000');
  // Keep the refresh cookie same-site when dev servers use different loopback aliases.
  const local = ['127.0.0.1', 'localhost'];
  if (typeof window !== 'undefined' && local.includes(url.hostname) &&
      local.includes(window.location.hostname)) {
    url.hostname = window.location.hostname;
  }
  return url.origin;
}

const config = { baseURL: apiOrigin(), withCredentials: true, timeout: 15000 };
const auth = axios.create(config);
const api = axios.create(config);
let access: string | undefined;
let refreshing: Promise<void> | undefined;

export async function sessionPost<T>(path: string, data?: unknown) {
  const csrf = await auth.get<{ token: string }>('/api/auth/csrf/');
  const result = await auth.post<T>(`/api/auth/${path}/`, data ?? {}, {
    headers: { 'X-CSRFToken': csrf.data.token },
  });
  return result.data;
}

export function setAccess(token?: string) {
  access = token;
  // Remove credentials left by the old localStorage-based login.
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
}

function refresh() {
  refreshing ??= sessionPost<{ access: string }>('token/refresh')
    .then(({ access }) => setAccess(access))
    .catch((error) => {
      setAccess();
      throw error;
    })
    .finally(() => { refreshing = undefined; });
  return refreshing;
}

export async function ensureSession() {
  if (!access) await refresh();
}

api.interceptors.request.use((request) => {
  if (access) request.headers.Authorization = `Bearer ${access}`;
  return request;
});

api.interceptors.response.use(undefined, async (error) => {
  const request = error.config;
  if (error.response?.status !== 401 || !request || request.retried || !access) {
    throw error;
  }
  request.retried = true;
  if (request.headers.Authorization === `Bearer ${access}`) await refresh();
  return api.request(request);
});

export default api;
