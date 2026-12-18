import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { UserProfile } from '@/types';

export type PortalScope = 'hod' | 'teacher' | 'student';

const PORTAL_STORAGE_KEYS: Record<PortalScope, { token: string; user: string }> = {
  hod: {
    token: 'cs_hod_access_token',
    user: 'cs_hod_user',
  },
  teacher: {
    token: 'cs_teacher_access_token',
    user: 'cs_teacher_user',
  },
  student: {
    token: 'cs_student_access_token',
    user: 'cs_student_user',
  },
};

// Clear legacy shared localStorage session keys once on startup so old tokens cannot leak across portals
try {
  localStorage.removeItem('class_sphere_access_token');
  localStorage.removeItem('class_sphere_user');
} catch {
  // Ignore storage restrictions
}

declare module 'axios' {
  export interface AxiosRequestConfig {
    _portalScope?: PortalScope;
  }
}

export function resolvePortalFromPath(pathname: string): PortalScope | null {
  if (pathname === '/faculty/login' || pathname.startsWith('/faculty/')) {
    return 'teacher';
  }
  if (
    pathname === '/student' ||
    pathname === '/student/login' ||
    pathname.startsWith('/student/')
  ) {
    return 'student';
  }
  if (
    pathname === '/hod' ||
    pathname === '/hod/login' ||
    pathname.startsWith('/hod/') ||
    pathname.startsWith('/dashboard') ||
    pathname.startsWith('/timetables') ||
    pathname === '/faculty' ||
    pathname.startsWith('/students') ||
    pathname.startsWith('/classes') ||
    pathname.startsWith('/notifications') ||
    pathname.startsWith('/sos') ||
    pathname.startsWith('/settings')
  ) {
    return 'hod';
  }
  return null;
}

export function getPortalToken(portal: PortalScope): string | null {
  try {
    return sessionStorage.getItem(PORTAL_STORAGE_KEYS[portal].token);
  } catch {
    return null;
  }
}

export function getPortalStoredUser(portal: PortalScope): UserProfile | null {
  try {
    const raw = sessionStorage.getItem(PORTAL_STORAGE_KEYS[portal].user);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as UserProfile;
    if (parsed && parsed.role !== portal) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function setPortalSession(
  portal: PortalScope,
  token: string,
  user: UserProfile
): void {
  try {
    sessionStorage.setItem(PORTAL_STORAGE_KEYS[portal].token, token);
    sessionStorage.setItem(PORTAL_STORAGE_KEYS[portal].user, JSON.stringify(user));
  } catch {
    // Ignore storage quota errors
  }
}

export function updatePortalStoredUser(portal: PortalScope, user: UserProfile): void {
  try {
    sessionStorage.setItem(PORTAL_STORAGE_KEYS[portal].user, JSON.stringify(user));
  } catch {
    // Ignore storage quota errors
  }
}

export function clearPortalSession(portal: PortalScope): void {
  try {
    sessionStorage.removeItem(PORTAL_STORAGE_KEYS[portal].token);
    sessionStorage.removeItem(PORTAL_STORAGE_KEYS[portal].user);
  } catch {
    // Ignore storage errors
  }
}

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export interface BackendHealthStatus {
  healthy: boolean;
  database: string;
  error?: string;
}

export function isBackendNetworkError(error: unknown): boolean {
  if (!axios.isAxiosError(error)) return false;
  if (error.response) return false;
  if (error.code === 'ECONNABORTED') return false;
  return true;
}

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const url = config.url || '';
  if (url.includes('/auth/login')) {
    return config;
  }
  const activePortal =
    config._portalScope ?? resolvePortalFromPath(window.location.pathname);
  if (activePortal) {
    config._portalScope = activePortal;
    const token = getPortalToken(activePortal);
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => {
    window.dispatchEvent(new CustomEvent('classsphere:backend-up'));
    return response;
  },
  (error: AxiosError<{ detail?: string }>) => {
    if (!error.response && error.code !== 'ECONNABORTED') {
      window.dispatchEvent(new CustomEvent('classsphere:backend-down'));
    } else if (error.response) {
      if (error.response.status === 503) {
        window.dispatchEvent(
          new CustomEvent('classsphere:backend-degraded', {
            detail: error.response.data?.detail,
          })
        );
      } else {
        window.dispatchEvent(new CustomEvent('classsphere:backend-up'));
      }
    }

    if (error.response?.status === 401) {
      const requestUrl = error.config?.url || '';
      if (!requestUrl.includes('/auth/login')) {
        const portal =
          error.config?._portalScope ??
          resolvePortalFromPath(window.location.pathname);
        if (portal) {
          clearPortalSession(portal);
          window.dispatchEvent(
            new CustomEvent('classsphere:unauthorized', { detail: { portal } })
          );
        }
      }
    }
    return Promise.reject(error);
  }
);

export async function checkBackendHealth(): Promise<BackendHealthStatus> {
  try {
    const response = await axios.get<{ status: string; database: string }>(
      `${API_BASE_URL}/health`,
      { timeout: 4500 }
    );
    const ok =
      response.status === 200 &&
      response.data?.status === 'healthy' &&
      response.data?.database === 'connected';
    return {
      healthy: ok,
      database: response.data?.database || 'unknown',
    };
  } catch (error) {
    return {
      healthy: false,
      database: 'disconnected',
      error: extractApiErrorMessage(
        error,
        'Unable to reach the Class Sphere backend server. Please verify the API service is running.'
      ),
    };
  }
}

export function extractApiErrorMessage(
  error: unknown,
  fallback = 'Something went wrong. Please try again.'
): string {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED' || error.message?.toLowerCase().includes('timeout')) {
      return 'The request timed out while waiting for the server or AI service. Please try again.';
    }
    if (!error.response) {
      return 'Unable to reach the Class Sphere backend server. Please verify the API service is running.';
    }
    const detail = error.response.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (error.response.status === 413) {
      return 'The selected file exceeds the maximum upload size limit.';
    }
    if (error.response.status >= 500) {
      return 'A server or database error occurred. Please try again shortly.';
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
