import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import {
  AUTH_EXPIRED_EVENT,
  authService,
  type LoginPayload,
} from '@/services/authService';
import { AuthContext, type AuthContextValue } from '@/contexts/authContextStore';
import type { UserAccount } from '@/types/esg';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserAccount | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const manualAuthRef = useRef(false);

  useEffect(() => {
    let active = true;
    void authService
      .me()
      .then((currentUser) => {
        if (active && !manualAuthRef.current) setUser(currentUser);
      })
      .catch(() => {
        if (active && !manualAuthRef.current) setUser(null);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    const expireSession = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, expireSession);
    return () => {
      active = false;
      window.removeEventListener(AUTH_EXPIRED_EVENT, expireSession);
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload) => {
    const loggedInUser = await authService.login(payload);
    manualAuthRef.current = true;
    setUser(loggedInUser);
  }, []);

  const logout = useCallback(async () => {
    manualAuthRef.current = true;
    await authService.logout();
    setUser(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, isAuthenticated: Boolean(user), isLoading, login, logout }),
    [user, isLoading, login, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
