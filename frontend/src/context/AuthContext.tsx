"use client";

import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  clearLegacyStoredToken,
  getCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
  setUnauthorizedHandler,
} from "@/services/api";
import type { LoginRequest, RegisterRequest, User } from "@/types/auth";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  /** True when a signed-in session ended on its own, so the login page can say so. */
  sessionExpired: boolean;
  login: (payload: LoginRequest) => Promise<User>;
  register: (payload: RegisterRequest) => Promise<User>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

/**
 * The session itself lives in httpOnly cookies the API sets; this context only mirrors who is signed
 * in. The API client renews the short-lived access cookie silently and calls the unauthorized
 * handler only when the session can't be renewed.
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);
  const userRef = useRef<User | null>(null);

  const applyUser = useCallback((next: User | null) => {
    userRef.current = next;
    setUser(next);
  }, []);

  const endSession = useCallback(
    (expired: boolean) => {
      applyUser(null);
      setSessionExpired(expired);
      // Never show one user's cached data to the next.
      queryClient.clear();
    },
    [applyUser, queryClient]
  );

  useEffect(() => {
    // Only a session that existed can expire; a visitor who never signed in is just signed out.
    setUnauthorizedHandler(() => endSession(userRef.current !== null));
    return () => setUnauthorizedHandler(null);
  }, [endSession]);

  useEffect(() => {
    clearLegacyStoredToken();
    getCurrentUser()
      .then(applyUser)
      .catch(() => applyUser(null))
      .finally(() => setIsLoading(false));
  }, [applyUser]);

  const login = useCallback(
    async (payload: LoginRequest) => {
      const response = await loginUser(payload);
      queryClient.clear();
      applyUser(response.user);
      setSessionExpired(false);
      return response.user;
    },
    [applyUser, queryClient]
  );

  const register = useCallback(
    async (payload: RegisterRequest) => {
      await registerUser(payload);
      return login({ email: payload.email, password: payload.password });
    },
    [login]
  );

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Even if the server is unreachable, drop the local session; the cookies expire on their own.
    }
    endSession(false);
  }, [endSession]);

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
