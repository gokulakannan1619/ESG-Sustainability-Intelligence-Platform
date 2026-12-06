import { apiClient } from './apiClient';
import { AUTH_EXPIRED_EVENT } from './authEvents';
import type { UserAccount } from '@/types/esg';

export { AUTH_EXPIRED_EVENT };

export interface LoginPayload {
  email: string;
  password: string;
}

export const authService = {
  login: async (payload: LoginPayload): Promise<UserAccount> => {
    const { data } = await apiClient.post<{ user: UserAccount }>('/auth/login', payload);
    return data.user;
  },
  me: async (): Promise<UserAccount> => {
    const { data } = await apiClient.get<UserAccount>('/auth/me');
    return data;
  },
  logout: async (): Promise<void> => {
    await apiClient.post('/auth/logout');
  },
};
