import axios, { type AxiosError } from 'axios';
import { env } from '@/config/env';

export interface ApiErrorPayload {
  error?: string;
  message?: string;
  details?: unknown;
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
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = window.localStorage.getItem('esg_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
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
