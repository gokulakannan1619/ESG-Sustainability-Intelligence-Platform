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
    _csrfRetry?: boolean;
    _gatewayRetryCount?: number;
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
  timeout: 60_000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

let refreshInProgress: Promise<void> | null = null;
let csrfTokenPromise: Promise<string> | null = null;
let memoryAccessToken: string | null = null;
let sessionEpoch = 0;

const ACCESS_TOKEN_KEY = 'esg_access_token';

export function getAuthAccessToken(): string | null {
  if (memoryAccessToken) return memoryAccessToken;
  try {
    memoryAccessToken = window.sessionStorage.getItem(ACCESS_TOKEN_KEY);
    return memoryAccessToken;
  } catch {
    return null;
  }
}

export function setAuthAccessToken(token: string | null): void {
  if (token) {
    sessionEpoch += 1;
  }
  memoryAccessToken = token;
  try {
    if (token) {
      window.sessionStorage.setItem(ACCESS_TOKEN_KEY, token);
    } else {
      window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
    }
  } catch {
    // Ignore storage access errors in restricted contexts.
  }
}

function csrfCookie(): string | undefined {
  return document.cookie
    .split('; ')
    .find((cookie) => cookie.startsWith('esg_csrf='))
    ?.slice('esg_csrf='.length);
}

async function fetchCsrfToken(): Promise<string> {
  if (!csrfTokenPromise) {
    csrfTokenPromise = apiClient
      .get<{ csrf_token: string }>('/auth/csrf')
      .then(({ data }) => data.csrf_token)
      .finally(() => {
        csrfTokenPromise = null;
      });
  }
  return csrfTokenPromise;
}

async function ensureCsrfToken(): Promise<string> {
  const existing = csrfCookie();
  if (existing) return decodeURIComponent(existing);
  return fetchCsrfToken();
}

apiClient.interceptors.request.use(async (config) => {
  const bearerToken = getAuthAccessToken();
  if (bearerToken) {
    config.headers.set('Authorization', `Bearer ${bearerToken}`);
  }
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
      const requestEpoch = sessionEpoch;
      try {
        if (!refreshInProgress) {
          refreshInProgress = apiClient
            .post<{ access_token?: string }>('/auth/refresh')
            .then(({ data }) => {
              if (data?.access_token) {
                setAuthAccessToken(data.access_token);
              }
            })
            .finally(() => {
              refreshInProgress = null;
            });
        }
        await refreshInProgress;
        return apiClient(config);
      } catch {
        if (requestEpoch === sessionEpoch) {
          setAuthAccessToken(null);
          window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
        }
      }
    }

    if (
      error.response?.status === 403 &&
      error.response?.data?.message === 'CSRF validation failed' &&
      config &&
      !config._csrfRetry
    ) {
      config._csrfRetry = true;
      const freshToken = await fetchCsrfToken();
      config.headers.set('X-CSRF-Token', freshToken);
      return apiClient(config);
    }

    const status = error.response?.status;
    if (
      status &&
      [502, 503, 504].includes(status) &&
      config &&
      (config._gatewayRetryCount ?? 0) < 2
    ) {
      const attempt = (config._gatewayRetryCount ?? 0) + 1;
      config._gatewayRetryCount = attempt;
      await new Promise((resolve) => setTimeout(resolve, attempt * 1500));
      return apiClient(config);
    }

    const message =
      status && [502, 503, 504].includes(status)
        ? `Backend service is waking up or temporarily unavailable (HTTP ${status}). Please wait a few seconds and try again.`
        : (error.response?.data?.message ??
          error.response?.data?.error ??
          error.message ??
          'Request failed');
    return Promise.reject(
      new ApiClientError(message, error.response?.status, error.response?.data?.details)
    );
  }
);
