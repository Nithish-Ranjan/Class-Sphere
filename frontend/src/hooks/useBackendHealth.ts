import { useCallback, useEffect, useState } from 'react';
import { checkBackendHealth } from '@/services/api';

export interface BackendConnectionState {
  isOnline: boolean;
  isChecking: boolean;
  database: string;
  error: string | null;
  recheck: () => Promise<boolean>;
}

export function useBackendHealth(pollIntervalMs = 15000): BackendConnectionState {
  const [isOnline, setIsOnline] = useState<boolean>(true);
  const [isChecking, setIsChecking] = useState<boolean>(true);
  const [database, setDatabase] = useState<string>('checking');
  const [error, setError] = useState<string | null>(null);

  const recheck = useCallback(async (): Promise<boolean> => {
    setIsChecking(true);
    const result = await checkBackendHealth();
    setIsOnline(result.healthy);
    setDatabase(result.database);
    setError(result.healthy ? null : result.error || 'Backend API is unreachable.');
    setIsChecking(false);
    return result.healthy;
  }, []);

  useEffect(() => {
    void recheck();

    const intervalId = window.setInterval(() => {
      void recheck();
    }, pollIntervalMs);

    const handleBackendUp = () => {
      setIsOnline(true);
      setDatabase('connected');
      setError(null);
    };

    const handleBackendDown = () => {
      setIsOnline(false);
      setDatabase('disconnected');
      setError(
        'Unable to reach the Class Sphere backend server. Please verify the API service is running.'
      );
    };

    const handleBackendDegraded = (event: Event) => {
      const detail = (event as CustomEvent<string | undefined>).detail;
      setIsOnline(false);
      setDatabase('disconnected');
      setError(detail || 'Backend database service is temporarily unavailable.');
    };

    const handleWindowFocus = () => {
      void recheck();
    };

    window.addEventListener('classsphere:backend-up', handleBackendUp);
    window.addEventListener('classsphere:backend-down', handleBackendDown);
    window.addEventListener('classsphere:backend-degraded', handleBackendDegraded);
    window.addEventListener('focus', handleWindowFocus);
    window.addEventListener('online', handleWindowFocus);
    window.addEventListener('offline', handleBackendDown);

    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener('classsphere:backend-up', handleBackendUp);
      window.removeEventListener('classsphere:backend-down', handleBackendDown);
      window.removeEventListener('classsphere:backend-degraded', handleBackendDegraded);
      window.removeEventListener('focus', handleWindowFocus);
      window.removeEventListener('online', handleWindowFocus);
      window.removeEventListener('offline', handleBackendDown);
    };
  }, [pollIntervalMs, recheck]);

  return { isOnline, isChecking, database, error, recheck };
}
