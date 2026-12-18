import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import {
  getHomePathForRole,
  getLoginPathForPortal,
  useAuth,
} from '@/hooks/useAuth';
import { LoadingState } from '@/components/common/LoadingState';
import { PortalScope } from '@/services/api';
import { UserRole } from '@/types';

interface ProtectedRouteProps {
  portal: PortalScope;
  allowedRoles?: UserRole[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  portal,
  allowedRoles,
}) => {
  const { isAuthenticated, isInitializing, user } = useAuth(portal);
  const location = useLocation();

  if (isInitializing) {
    return <LoadingState fullScreen label="Verifying Class Sphere portal session..." />;
  }

  if (!isAuthenticated || !user) {
    return (
      <Navigate
        to={getLoginPathForPortal(portal)}
        replace
        state={{ from: location }}
      />
    );
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={getHomePathForRole(user.role)} replace />;
  }

  return <Outlet />;
};
