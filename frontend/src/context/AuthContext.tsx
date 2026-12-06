import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { apiRequest } from '../lib/api';
import type { UserInfo } from '../types';

export interface RegisterPayload {
  username: string;
  first_name?: string;
  email?: string;
  password: string;
  password_confirm: string;
  invite_code?: string;
}

interface AuthMeResponse {
  authenticated: boolean;
  user: UserInfo | null;
  registration_enabled?: boolean;
  invite_code_required?: boolean;
}

interface AuthContextValue {
  user: UserInfo | null;
  loading: boolean;
  registrationEnabled: boolean;
  inviteCodeRequired: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [registrationEnabled, setRegistrationEnabled] = useState(true);
  const [inviteCodeRequired, setInviteCodeRequired] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const data = await apiRequest<AuthMeResponse>('/api/auth/me/');
      setUser(data.authenticated ? data.user : null);
      if (typeof data.registration_enabled === 'boolean') {
        setRegistrationEnabled(data.registration_enabled);
      }
      if (typeof data.invite_code_required === 'boolean') {
        setInviteCodeRequired(data.invite_code_required);
      }
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (username: string, password: string) => {
    // Garante cookie CSRF antes do POST
    await apiRequest('/api/auth/me/');
    const data = await apiRequest<{ ok: boolean; user: UserInfo }>('/api/auth/login/', {
      method: 'POST',
      body: { username, password },
    });
    setUser(data.user);
  };

  const register = async (payload: RegisterPayload) => {
    // Garante cookie CSRF antes do POST
    await apiRequest('/api/auth/me/');
    const data = await apiRequest<{ ok: boolean; user: UserInfo }>('/api/auth/register/', {
      method: 'POST',
      body: payload,
    });
    setUser(data.user);
  };

  const logout = async () => {
    await apiRequest('/api/auth/logout/', { method: 'POST' });
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        registrationEnabled,
        inviteCodeRequired,
        login,
        register,
        logout,
        refresh,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth deve ser usado dentro de AuthProvider');
  }
  return ctx;
}
