import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { LogOut, Menu, RefreshCw, WifiOff, X, LucideIcon } from 'lucide-react';
import { BrandLogo } from '@/components/common/BrandLogo';
import { getLoginPathForPortal, useAuth } from '@/hooks/useAuth';
import { useBackendHealth } from '@/hooks/useBackendHealth';
import { PortalScope } from '@/services/api';

export interface PortalNavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

interface PortalShellProps {
  portal: PortalScope;
  theme: 'hod' | 'teacher' | 'student';
  portalLabel: string;
  homePath: string;
  navItems: PortalNavItem[];
  maxWidthClass?: string;
}

export const PortalShell: React.FC<PortalShellProps> = ({
  portal,
  theme,
  portalLabel,
  homePath,
  navItems,
  maxWidthClass = 'max-w-7xl',
}) => {
  const { user, logout } = useAuth(portal);
  const backendHealth = useBackendHealth();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && mobileMenuOpen) {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileMenuOpen]);

  const handleLogout = async () => {
    setIsLoggingOut(true);
    setMobileMenuOpen(false);
    await logout(portal);
    navigate(getLoginPathForPortal(portal), { replace: true });
  };

  return (
    <div data-theme={theme} className="min-h-screen bg-canvas text-ink-primary flex flex-col">
      <header className="sticky top-0 z-30 border-b border-border-subtle bg-surface/95 backdrop-blur">
        <div className="h-1 w-full bg-brand-gold" aria-hidden="true" />
        {/* Top Identity & Session Bar */}
        <div
          className={`mx-auto flex ${maxWidthClass} items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8`}
        >
          <div className="flex min-w-0 items-center gap-3">
            <NavLink to={homePath} className="focus:outline-none">
              <BrandLogo subtitle={portalLabel} />
            </NavLink>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            {user && (
              <div className="hidden sm:flex flex-col items-end text-right leading-tight">
                <span className="text-sm font-semibold text-ink-primary truncate max-w-[200px]">
                  {user.full_name}
                </span>
                <span className="text-xs text-ink-muted">
                  {portalLabel.replace(' Portal', '')} •{' '}
                  {user.department_code || 'Class Sphere'}
                </span>
              </div>
            )}

            <button
              type="button"
              onClick={() => void handleLogout()}
              disabled={isLoggingOut}
              className="hidden sm:inline-flex btn-secondary px-3 py-1.5 text-xs font-semibold"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>{isLoggingOut ? 'Signing out...' : 'Logout'}</span>
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={mobileMenuOpen}
              className="inline-flex lg:hidden min-h-[40px] min-w-[40px] items-center justify-center rounded-control border border-border-subtle bg-surface-elevated p-2 text-ink-primary hover:bg-surface-muted transition-colors"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Desktop & Large Tablet Navigation Strip (wraps cleanly without overflow) */}
        <div className="hidden lg:block border-t border-border-subtle/80 bg-surface-elevated/35">
          <nav
            aria-label={`${portalLabel} navigation`}
            className={`mx-auto flex ${maxWidthClass} flex-wrap items-center gap-1 px-4 py-1.5 sm:px-6 lg:px-8`}
          >
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `nav-link-item ${isActive ? 'nav-link-active' : 'nav-link-idle'}`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        {/* Mobile & Tablet Drawer (< lg) */}
        {mobileMenuOpen && (
          <div className="border-t border-border-subtle bg-surface px-4 py-3 lg:hidden max-h-[75vh] overflow-y-auto">
            <nav aria-label={`Mobile ${portalLabel} navigation`} className="flex flex-col gap-1">
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `nav-link-item w-full min-h-[44px] ${
                      isActive ? 'nav-link-active' : 'nav-link-idle'
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-3">
              <div className="text-xs min-w-0">
                <p className="font-semibold text-ink-primary truncate">
                  {user?.full_name || portalLabel}
                </p>
                <p className="text-ink-muted truncate">
                  {user?.department_name || portalLabel}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void handleLogout()}
                disabled={isLoggingOut}
                className="btn-secondary px-3.5 py-2 text-xs"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>{isLoggingOut ? 'Signing out...' : 'Logout'}</span>
              </button>
            </div>
          </div>
        )}
      </header>

      <main className={`mx-auto w-full ${maxWidthClass} flex-1 px-4 py-5 sm:px-6 sm:py-6 lg:px-8 lg:py-8`}>
        {!backendHealth.isOnline && (
          <div
            role="alert"
            className="mb-6 flex flex-col gap-3 rounded-card border border-status-danger/35 bg-status-danger-bg px-4 py-3.5 text-status-danger sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="flex items-start gap-2.5">
              <WifiOff className="mt-0.5 h-5 w-5 shrink-0" />
              <div className="text-sm">
                <p className="font-semibold">Backend Connection Unavailable</p>
                <p className="text-xs">
                  {backendHealth.error ||
                    'Unable to reach the Class Sphere backend server. Actions requiring live verification are disabled until connectivity returns.'}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void backendHealth.recheck()}
              disabled={backendHealth.isChecking}
              className="btn-secondary shrink-0 border-status-danger/30 bg-white px-3 py-1.5 text-xs font-semibold text-status-danger hover:bg-status-danger-bg"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${backendHealth.isChecking ? 'animate-spin' : ''}`}
              />
              {backendHealth.isChecking ? 'Checking...' : 'Retry Connection'}
            </button>
          </div>
        )}
        <Outlet />
      </main>
    </div>
  );
};
