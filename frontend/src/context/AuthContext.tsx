"use client";

import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  getCurrentUser,
  getStoredToken,
  loginUser,
  registerUser,
  setStoredToken,
  setUnauthorizedHandler,
} from "@/services/api";
import type { LoginRequest, RegisterRequest, User } from "@/types/auth";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  /** True when the last session ended because it expired, so the login page can say so. */
  sessionExpired: boolean;
  login: (payload: LoginRequest) => Promise<User>;
  register: (payload: RegisterRequest) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);

  const endSession = useCallback(
    (expired: boolean) => {
      setStoredToken(null);
      setUser(null);
      setSessionExpired(expired);
      // Never show one user's cached data to the next.
      queryClient.clear();
    },
    [queryClient]
  );

  useEffect(() => {
    setUnauthorizedHandler(() => endSession(true));
    return () => setUnauthorizedHandler(null);
  }, [endSession]);

  useEffect(() => {
    const restoreSession = getStoredToken()
      ? getCurrentUser()
          .then(setUser)
          .catch(() => {
            setStoredToken(null);
            setUser(null);
          })
      : Promise.resolve();
    restoreSession.finally(() => setIsLoading(false));
  }, []);

  const login = useCallback(
    async (payload: LoginRequest) => {
      const response = await loginUser(payload);
      queryClient.clear();
      setStoredToken(response.access_token);
      setUser(response.user);
      setSessionExpired(false);
      return response.user;
    },
    [queryClient]
  );

  const register = useCallback(
    async (payload: RegisterRequest) => {
      await registerUser(payload);
      return login({ email: payload.email, password: payload.password });
    },
    [login]
  );

  const logout = useCallback(() => endSession(false), [endSession]);

  return (
    <AuthContext.Provider value={{ user, isLoading, sessionExpired, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
