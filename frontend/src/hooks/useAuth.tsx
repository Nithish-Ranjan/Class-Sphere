import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import {
  PortalScope,
  clearPortalSession,
  extractApiErrorMessage,
  getPortalStoredUser,
  getPortalToken,
  resolvePortalFromPath,
  setPortalSession,
  updatePortalStoredUser,
} from '@/services/api';
import { authService } from '@/services/authService';
import { UserProfile, UserRole } from '@/types';

export const PORTALS: PortalScope[] = ['hod', 'teacher', 'student'];

export function getHomePathForRole(role?: UserRole | null): string {
  if (role === 'teacher') return '/faculty/dashboard';
  if (role === 'student') return '/student/dashboard';
  return '/dashboard';
}

export function getLoginPathForPortal(portal: PortalScope): string {
  if (portal === 'teacher') return '/faculty/login';
  if (portal === 'student') return '/student/login';
  return '/hod/login';
}

interface PortalSessionState {
  user: UserProfile | null;
  token: string | null;
  isInitializing: boolean;
}

type PortalSessionsMap = Record<PortalScope, PortalSessionState>;

function buildInitialSessions(): PortalSessionsMap {
  return {
    hod: {
      user: getPortalStoredUser('hod'),
      token: getPortalToken('hod'),
      isInitializing: true,
    },
    teacher: {
      user: getPortalStoredUser('teacher'),
      token: getPortalToken('teacher'),
      isInitializing: true,
    },
    student: {
      user: getPortalStoredUser('student'),
      token: getPortalToken('student'),
      isInitializing: true,
    },
  };
}

interface GlobalAuthContextValue {
  sessions: PortalSessionsMap;
  login: (email: string, password: string, portal: PortalScope) => Promise<UserProfile>;
  logout: (portal: PortalScope) => Promise<void>;
  refreshUser: (portal: PortalScope) => Promise<void>;
  updateLocalUser: (updated: UserProfile, portal: PortalScope) => void;
}

const AuthContext = createContext<GlobalAuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [sessions, setSessions] = useState<PortalSessionsMap>(buildInitialSessions);

  const clearPortal = useCallback((portal: PortalScope) => {
    clearPortalSession(portal);
    setSessions((prev) => ({
      ...prev,
      [portal]: {
        user: null,
        token: null,
        isInitializing: false,
      },
    }));
  }, []);

  const refreshUser = useCallback(
    async (portal: PortalScope) => {
      const activeToken = getPortalToken(portal);
      if (!activeToken) {
        clearPortal(portal);
        return;
      }
      try {
        const profile = await authService.getMe(portal);
        if (profile.role !== portal) {
          clearPortal(portal);
          return;
        }
        updatePortalStoredUser(portal, profile);
        setSessions((prev) => ({
          ...prev,
          [portal]: {
            user: profile,
            token: activeToken,
            isInitializing: false,
          },
        }));
      } catch {
        clearPortal(portal);
      }
    },
    [clearPortal]
  );

  useEffect(() => {
    let mounted = true;
    (async () => {
      await Promise.allSettled(
        PORTALS.map(async (portal) => {
          if (getPortalToken(portal)) {
            await refreshUser(portal);
          } else if (mounted) {
            setSessions((prev) => ({
              ...prev,
              [portal]: { ...prev[portal], isInitializing: false },
            }));
          }
        })
      );
    })();

    const handleUnauthorized = (event: Event) => {
      const customEvent = event as CustomEvent<{ portal?: PortalScope }>;
      const targetPortal = customEvent.detail?.portal;
      if (targetPortal) {
        clearPortal(targetPortal);
      }
    };
    window.addEventListener('classsphere:unauthorized', handleUnauthorized);

    return () => {
      mounted = false;
      window.removeEventListener('classsphere:unauthorized', handleUnauthorized);
    };
  }, [clearPortal, refreshUser]);

  const login = useCallback(
    async (email: string, password: string, portal: PortalScope): Promise<UserProfile> => {
      try {
        const response = await authService.login(email, password, portal);
        if (response.user.role !== portal) {
          throw new Error(
            `This account belongs to ${response.user.role.toUpperCase()} and cannot sign into the ${portal.toUpperCase()} portal.`
          );
        }
        setPortalSession(portal, response.access_token, response.user);
        setSessions((prev) => ({
          ...prev,
          [portal]: {
            user: response.user,
            token: response.access_token,
            isInitializing: false,
          },
        }));
        return response.user;
      } catch (error) {
        throw new Error(extractApiErrorMessage(error, 'Unable to sign in.'));
      }
    },
    []
  );

  const logout = useCallback(
    async (portal: PortalScope) => {
      try {
        if (getPortalToken(portal)) {
          await authService.logout(portal);
        }
      } catch {
        // Clear only this portal's local session even if token already expired
      } finally {
        clearPortal(portal);
      }
    },
    [clearPortal]
  );

  const updateLocalUser = useCallback((updated: UserProfile, portal: PortalScope) => {
    updatePortalStoredUser(portal, updated);
    setSessions((prev) => ({
      ...prev,
      [portal]: {
        ...prev[portal],
        user: updated,
      },
    }));
  }, []);

  return (
    <AuthContext.Provider
      value={{
        sessions,
        login,
        logout,
        refreshUser,
        updateLocalUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export interface AuthContextValue {
  portal: PortalScope;
  user: UserProfile | null;
  token: string | null;
  isInitializing: boolean;
  isAuthenticated: boolean;
  portalSessions: PortalSessionsMap;
  login: (email: string, password: string, portalOverride?: PortalScope) => Promise<UserProfile>;
  logout: (portalOverride?: PortalScope) => Promise<void>;
  refreshUser: (portalOverride?: PortalScope) => Promise<void>;
  updateLocalUser: (updated: UserProfile, portalOverride?: PortalScope) => void;
}

export function useAuth(portalOverride?: PortalScope): AuthContextValue {
  const ctx = useContext(AuthContext);
  const location = useLocation();
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }

  const resolvedPortal: PortalScope =
    portalOverride ?? resolvePortalFromPath(location.pathname) ?? 'hod';
  const session = ctx.sessions[resolvedPortal];

  return {
    portal: resolvedPortal,
    user: session.user,
    token: session.token,
    isInitializing: session.isInitializing,
    isAuthenticated: Boolean(
      session.token && session.user && session.user.role === resolvedPortal
    ),
    portalSessions: ctx.sessions,
    login: (email, password, p) => ctx.login(email, password, p ?? resolvedPortal),
    logout: (p) => ctx.logout(p ?? resolvedPortal),
    refreshUser: (p) => ctx.refreshUser(p ?? resolvedPortal),
    updateLocalUser: (updated, p) => ctx.updateLocalUser(updated, p ?? resolvedPortal),
  };
}
