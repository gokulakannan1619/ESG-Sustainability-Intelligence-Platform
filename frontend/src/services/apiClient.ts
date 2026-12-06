import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios';
import { env } from '@/config/env';
import { AUTH_EXPIRED_EVENT } from './authEvents';

export interface ApiErrorPayload {
  error?: string;
  message?: string;
  details?: unknown;
}

declare module 'axios' {
  interface InternalAxiosRequestConfig {
    _authRetry?: boolean;
  }
}

export class ApiClientError extends Error {
  status: number | undefined;
  details: unknown;

  constructor(message: string, status?: number, details?: unknown) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.details = details;
  }
}

export const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 15_000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

let refreshInProgress: Promise<void> | null = null;

function csrfCookie(): string | undefined {
  return document.cookie
    .split('; ')
    .find((cookie) => cookie.startsWith('esg_csrf='))
    ?.slice('esg_csrf='.length);
}

async function ensureCsrfToken(): Promise<string> {
  const existing = csrfCookie();
  if (existing) return decodeURIComponent(existing);
  const { data } = await apiClient.get<{ csrf_token: string }>('/auth/csrf');
  return data.csrf_token;
}

apiClient.interceptors.request.use(async (config) => {
  const method = config.method?.toUpperCase();
  if (method && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const token = await ensureCsrfToken();
    config.headers.set('X-CSRF-Token', token);
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiErrorPayload>) => {
    const config = error.config as InternalAxiosRequestConfig | undefined;
    const authPath = config?.url?.includes('/auth/login') || config?.url?.includes('/auth/refresh');
    if (error.response?.status === 401 && config && !config._authRetry && !authPath) {
      config._authRetry = true;
      try {
        if (!refreshInProgress) {
          refreshInProgress = apiClient
            .post('/auth/refresh')
            .then(() => undefined)
            .finally(() => {
              refreshInProgress = null;
            });
        }
        await refreshInProgress;
        return apiClient(config);
      } catch {
        window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
      }
    }

    const message =
      error.response?.data?.message ??
      error.response?.data?.error ??
      error.message ??
      'Request failed';
    return Promise.reject(
      new ApiClientError(message, error.response?.status, error.response?.data?.details)
    );
  }
);
