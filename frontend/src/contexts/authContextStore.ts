import { createContext } from 'react';
import type { LoginPayload } from '@/services/authService';
import type { UserAccount } from '@/types/esg';

export interface AuthContextValue {
  user: UserAccount | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  logout: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
