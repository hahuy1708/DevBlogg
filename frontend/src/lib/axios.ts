import axios from 'axios';

declare module 'axios' {
  interface AxiosRequestConfig {
    accountId?: string;
  }
}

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
let accountId: string | undefined;
let refreshing: Promise<void> | undefined;
const accountChanged = 'Your account changed. Copy any unsaved text and sign back in to the original account.';

if (typeof window !== 'undefined') {
  window.addEventListener('storage', (event) => {
    if (event.key === 'devblogg.session' && event.newValue !== accountId) {
      window.location.reload();
    }
  });
}

async function sendSessionRequest<T>(path: string, data?: unknown) {
  const csrf = await auth.get<{ token: string }>('/api/auth/csrf/');
  const result = await auth.post<T>(`/api/auth/${path}/`, data ?? {}, {
    headers: { 'X-CSRFToken': csrf.data.token },
  });
  return result.data;
}

export async function sessionPost<T>(path: string, data?: unknown): Promise<T> {
  const send = () => sendSessionRequest<T>(path, data);
  // Tabs share one rotating cookie. Serialize the CSRF + POST pair across tabs.
  return navigator.locks ? await navigator.locks.request('devblogg-session', send) : send();
}

export function setAccess(token?: string, userId?: string) {
  access = token;
  accountId = userId;
  if (userId) localStorage.setItem('devblogg.session', userId);
  else localStorage.removeItem('devblogg.session');
  // Remove credentials left by the old localStorage-based login.
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
}

function refresh() {
  refreshing ??= sessionPost<{ access: string; user_id: string }>('token/refresh')
    .then(({ access, user_id }) => {
      // Cancelling a reload can leave a private form open across a cookie change.
      if (accountId && accountId !== user_id) throw new Error(accountChanged);
      setAccess(access, user_id);
    })
    .catch((error) => {
      if (axios.isAxiosError(error) && error.response?.status === 401) setAccess();
      throw error;
    })
    .finally(() => { refreshing = undefined; });
  return refreshing;
}

export async function ensureSession() {
  if (!access) await refresh();
}

api.interceptors.request.use((request) => {
  // A queued write can outlive the original sign-in, even in the same tab.
  request.accountId ??= accountId;
  if (request.accountId !== accountId || (accountId && localStorage.getItem('devblogg.session') !== accountId)) {
    throw new Error(accountChanged);
  }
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
  // Never replay one account's edits with another tab's credentials.
  if (!request.accountId || request.accountId !== accountId) throw error;
  return api.request(request);
});

export default api;
