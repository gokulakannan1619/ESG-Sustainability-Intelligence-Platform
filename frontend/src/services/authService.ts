import { apiClient, setAuthAccessToken } from './apiClient';
import { AUTH_EXPIRED_EVENT } from './authEvents';
import type { UserAccount } from '@/types/esg';

export { AUTH_EXPIRED_EVENT };

export interface LoginPayload {
  email: string;
  password: string;
}

export const authService = {
  login: async (payload: LoginPayload): Promise<UserAccount> => {
    const { data } = await apiClient.post<{ user: UserAccount; access_token?: string }>(
      '/auth/login',
      payload
    );
    if (data.access_token) {
      setAuthAccessToken(data.access_token);
    }
    return data.user;
  },
  me: async (): Promise<UserAccount> => {
    const { data } = await apiClient.get<UserAccount>('/auth/me');
    return data;
  },
  logout: async (): Promise<void> => {
    try {
      await apiClient.post('/auth/logout');
    } finally {
      setAuthAccessToken(null);
    }
  },
};
