import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  getCurrentUser,
  getStoredToken,
  loginUser,
  logoutUser,
  registerUser,
  storeToken,
  updateProfile,
} from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [initializing, setInitializing] = useState(true);

  const clearSession = useCallback(() => {
    storeToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;
    async function restore() {
      if (!getStoredToken()) {
        setInitializing(false);
        return;
      }
      try {
        const me = await getCurrentUser();
        if (active) setUser(me);
      } catch {
        if (active) clearSession();
      } finally {
        if (active) setInitializing(false);
      }
    }
    restore();
    const onExpired = () => clearSession();
    window.addEventListener("auth:expired", onExpired);
    return () => {
      active = false;
      window.removeEventListener("auth:expired", onExpired);
    };
  }, [clearSession]);

  const login = useCallback(async (email, password) => {
    const result = await loginUser({ email, password });
    storeToken(result.token);
    setUser(result.user);
    return result.user;
  }, []);

  const register = useCallback(async (payload) => {
    const result = await registerUser(payload);
    storeToken(result.token);
    setUser(result.user);
    return result.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Local logout must still succeed if the token expired or the API is offline.
    }
    clearSession();
  }, [clearSession]);

  const updateName = useCallback(async (name) => {
    const updated = await updateProfile({ name });
    setUser(updated);
    return updated;
  }, []);

  const value = useMemo(
    () => ({ user, initializing, login, register, logout, updateName }),
    [user, initializing, login, register, logout, updateName],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
