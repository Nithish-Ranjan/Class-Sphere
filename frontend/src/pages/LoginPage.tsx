import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  Eye,
  EyeOff,
  GraduationCap,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { BrandLogo } from '@/components/common/BrandLogo';
import {
  PORTALS,
  getHomePathForRole,
  getLoginPathForPortal,
  useAuth,
} from '@/hooks/useAuth';
import { useBackendHealth } from '@/hooks/useBackendHealth';
import { PortalScope } from '@/services/api';

interface PortalConfig {
  id: PortalScope;
  theme: 'hod' | 'teacher' | 'student';
  title: string;
  badge: string;
  description: string;
  emailPlaceholder: string;
  icon: React.ReactNode;
}

const PORTAL_CONFIGS: Record<PortalScope, PortalConfig> = {
  hod: {
    id: 'hod',
    theme: 'hod',
    title: 'HOD Portal Sign In',
    badge: 'Head of Department Portal',
    description:
      'Manage department timetables, faculty assignments, student cohorts, and SOS oversight.',
    emailPlaceholder: 'hod.cse@classsphere.edu',
    icon: <Building2 className="h-4 w-4" />,
  },
  teacher: {
    id: 'teacher',
    theme: 'teacher',
    title: 'Faculty Portal Sign In',
    badge: 'Faculty Portal',
    description:
      'View your HOD-published timetable, run classroom photo face-detection attendance, and manage class logs.',
    emailPlaceholder: 'faculty@classsphere.edu',
    icon: <Users className="h-4 w-4" />,
  },
  student: {
    id: 'student',
    theme: 'student',
    title: 'Student Portal Sign In',
    badge: 'Student Portal',
    description:
      'Complete one-time biometric face enrollment and view your verified class attendance and SOS updates.',
    emailPlaceholder: 'student@classsphere.edu',
    icon: <GraduationCap className="h-4 w-4" />,
  },
};

interface LoginPageProps {
  portal?: PortalScope;
}

export const LoginPage: React.FC<LoginPageProps> = ({ portal }) => {
  const activePortalConfig = portal ? PORTAL_CONFIGS[portal] : null;
  const auth = useAuth(portal ?? 'hod');
  const backendHealth = useBackendHealth(15000);
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const requestedFromPath =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || null;

  useEffect(() => {
    if (portal && auth.isAuthenticated && auth.user && auth.user.role === portal) {
      navigate(getHomePathForRole(auth.user.role), { replace: true });
    }
  }, [portal, auth.isAuthenticated, auth.user, navigate]);

  const validate = (): boolean => {
    const errors: { email?: string; password?: string } = {};
    const trimmedEmail = email.trim();

    if (!trimmedEmail) {
      errors.email = 'Please enter your institutional email address.';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = 'Please enter a valid email address (e.g., user@classsphere.edu).';
    }

    if (!password) {
      errors.password = 'Please enter your password.';
    } else if (password.length < 6) {
      errors.password = 'Password must be at least 6 characters.';
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!portal) return;
    setSubmitError(null);

    if (!validate()) {
      return;
    }

    setIsSubmitting(true);
    try {
      const signedInUser = await auth.login(email.trim(), password, portal);
      const safeFrom =
        requestedFromPath &&
        !requestedFromPath.endsWith('/login') &&
        requestedFromPath !== '/'
          ? requestedFromPath
          : null;
      navigate(safeFrom || getHomePathForRole(signedInUser.role), { replace: true });
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : 'Unable to sign in. Please check your credentials.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      data-theme={activePortalConfig?.theme || 'hod'}
      className="min-h-screen bg-canvas text-ink-primary lg:grid lg:grid-cols-12"
    >
      {/* Left Column — Class Sphere Branding & Portal Auth */}
      <div className="anim-panel-enter flex flex-col justify-between bg-surface px-5 py-7 sm:px-10 sm:py-10 lg:col-span-5 lg:border-r lg:border-border-subtle lg:px-12 lg:py-10">
        <div className="flex items-center justify-between gap-3">
          <Link to="/login" className="focus:outline-none">
            <BrandLogo subtitle="Academic Platform" />
          </Link>
          {activePortalConfig && (
            <Link
              to="/login"
              className="text-xs font-semibold text-ink-secondary hover:text-brand-gold-hover transition-colors"
            >
              All Portals
            </Link>
          )}
        </div>

        <div className="mx-auto my-8 w-full max-w-md lg:my-6">
          {!activePortalConfig ? (
            /* Portal Launcher (/login and /) */
            <div className="space-y-5">
              <div>
                <div className="inline-flex items-center gap-2 rounded-pill border border-brand-gold/25 bg-brand-soft px-3 py-1 text-xs font-semibold text-brand-gold-hover mb-4">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Independent Role Portals
                </div>
                <h1 className="font-display text-2xl font-bold tracking-tight text-ink-primary sm:text-4xl">
                  Welcome to Class Sphere
                </h1>
                <p className="mt-2 text-sm leading-relaxed text-ink-secondary">
                  Choose your academic portal to sign in. HOD, Faculty, and Student sessions run
                  independently so multiple portals can operate simultaneously.
                </p>
              </div>

              {!backendHealth.isOnline && (
                <div
                  role="alert"
                  className="rounded-control border border-status-warning/35 bg-status-warning-bg px-4 py-3 text-xs font-medium text-status-warning flex items-center justify-between gap-2"
                >
                  <span>
                    {backendHealth.error || 'Backend API server is currently unreachable.'}
                  </span>
                  <button
                    type="button"
                    onClick={() => void backendHealth.recheck()}
                    className="shrink-0 font-semibold underline"
                  >
                    Retry
                  </button>
                </div>
              )}

              <div className="space-y-3">
                {PORTALS.map((portalKey) => {
                  const cfg = PORTAL_CONFIGS[portalKey];
                  const activeSession = auth.portalSessions[portalKey];
                  const isSignedInHere = Boolean(
                    activeSession.token && activeSession.user?.role === portalKey
                  );
                  return (
                    <Link
                      key={portalKey}
                      to={getLoginPathForPortal(portalKey)}
                      className="group flex items-center justify-between gap-3 rounded-card border border-border-subtle bg-surface-elevated/45 p-4 transition-all duration-200 hover:border-brand-gold/55 hover:bg-brand-soft/35 hover:-translate-y-[1px]"
                    >
                      <div className="flex items-start gap-3">
                        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
                          {cfg.icon}
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-bold text-ink-primary">
                              {cfg.badge}
                            </span>
                            {isSignedInHere && activeSession.user && (
                              <span className="rounded-full bg-status-success-bg px-2 py-0.5 text-[10px] font-semibold text-status-success">
                                Signed in: {activeSession.user.full_name}
                              </span>
                            )}
                          </div>
                          <p className="mt-0.5 text-xs text-ink-secondary">
                            {cfg.description}
                          </p>
                        </div>
                      </div>
                      <ArrowRight className="h-4 w-4 shrink-0 text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:text-brand-gold-hover" />
                    </Link>
                  );
                })}
              </div>
            </div>
          ) : (
            /* Portal-Specific Sign-In Form (/hod/login, /faculty/login, /student/login) */
            <div>
              <div className="inline-flex items-center gap-2 rounded-pill border border-brand-gold/25 bg-brand-soft px-3 py-1 text-xs font-semibold text-brand-gold-hover mb-4">
                {activePortalConfig.icon}
                <span>{activePortalConfig.badge}</span>
              </div>

              <h1 className="font-display text-2xl font-bold tracking-tight text-ink-primary sm:text-3xl">
                {activePortalConfig.title}
              </h1>
              <p className="mt-2 text-sm leading-relaxed text-ink-secondary">
                {activePortalConfig.description}
              </p>

              {!backendHealth.isOnline && (
                <div
                  role="alert"
                  className="mt-5 rounded-control border border-status-warning/35 bg-status-warning-bg px-4 py-3 text-xs font-medium text-status-warning flex items-center justify-between gap-2"
                >
                  <span>
                    {backendHealth.error || 'Backend API server is currently unreachable.'}
                  </span>
                  <button
                    type="button"
                    onClick={() => void backendHealth.recheck()}
                    className="shrink-0 font-semibold underline"
                  >
                    Retry
                  </button>
                </div>
              )}

              {submitError && (
                <div
                  role="alert"
                  className="anim-panel-enter mt-5 rounded-control border border-status-danger/30 bg-status-danger-bg px-4 py-3 text-sm font-medium text-status-danger"
                >
                  {submitError}
                </div>
              )}

              <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-5">
                <div>
                  <label htmlFor={`portal-email-${portal}`} className="label-text">
                    Email Address
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                    <input
                      id={`portal-email-${portal}`}
                      name="email"
                      type="email"
                      autoComplete="email"
                      placeholder={activePortalConfig.emailPlaceholder}
                      value={email}
                      onChange={(e) => {
                        setEmail(e.target.value);
                        if (fieldErrors.email) {
                          setFieldErrors((prev) => ({ ...prev, email: undefined }));
                        }
                      }}
                      aria-invalid={Boolean(fieldErrors.email)}
                      className={`input-control pl-10 ${
                        fieldErrors.email ? 'border-status-danger focus:border-status-danger' : ''
                      }`}
                    />
                  </div>
                  {fieldErrors.email && (
                    <p className="mt-1.5 text-xs font-medium text-status-danger">
                      {fieldErrors.email}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor={`portal-password-${portal}`} className="label-text">
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
                    <input
                      id={`portal-password-${portal}`}
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="current-password"
                      placeholder="Enter your password"
                      value={password}
                      onChange={(e) => {
                        setPassword(e.target.value);
                        if (fieldErrors.password) {
                          setFieldErrors((prev) => ({ ...prev, password: undefined }));
                        }
                      }}
                      aria-invalid={Boolean(fieldErrors.password)}
                      className={`input-control pl-10 pr-11 ${
                        fieldErrors.password ? 'border-status-danger focus:border-status-danger' : ''
                      }`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((prev) => !prev)}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-ink-muted hover:bg-surface-elevated hover:text-ink-primary transition-colors"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  {fieldErrors.password && (
                    <p className="mt-1.5 text-xs font-medium text-status-danger">
                      {fieldErrors.password}
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="btn-primary w-full py-3 text-sm font-semibold"
                >
                  {isSubmitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Signing in...
                    </>
                  ) : (
                    `Sign In to ${activePortalConfig.badge}`
                  )}
                </button>
              </form>

              <div className="mt-6 rounded-control border border-border-subtle bg-surface-elevated/45 p-3 text-xs text-ink-secondary">
                <span className="font-semibold text-ink-primary">Other portals:</span>{' '}
                <div className="mt-1.5 flex flex-wrap gap-2">
                  {PORTALS.filter((p) => p !== portal).map((other) => (
                    <Link
                      key={other}
                      to={getLoginPathForPortal(other)}
                      className="inline-flex items-center gap-1 rounded-md border border-border-strong bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink-primary hover:border-brand-gold hover:text-brand-gold-hover transition-colors"
                    >
                      {PORTAL_CONFIGS[other].icon}
                      <span>{PORTAL_CONFIGS[other].badge}</span>
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-4 text-xs text-ink-muted">
          <span>Class Sphere Academic Platform</span>
          <span>Argon2id &amp; JWT Protected</span>
        </div>
      </div>

      {/* Right Column — Realistic Modern Classroom Visual */}
      <div className="flex flex-col justify-center bg-surface-elevated/55 px-5 py-6 sm:px-10 sm:py-8 lg:col-span-7 lg:px-12 lg:py-10">
        <div className="mx-auto w-full max-w-3xl space-y-4">
          <div className="relative overflow-hidden rounded-card border border-border-subtle bg-surface shadow-elevated">
            <img
              src="/images/class-sphere-campus.jpg"
              alt="Modern university seminar room with students seated at desks and a lecturer supervising with a smart attendance tablet"
              className="aspect-[4/3] w-full max-h-[540px] object-cover object-center"
            />
            <div className="border-t border-border-subtle bg-surface/95 px-5 py-4 sm:px-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-highlight">
                    Smart Academic Governance
                  </p>
                  <h2 className="font-display text-lg font-bold text-ink-primary sm:text-xl">
                    Classroom-First Timetable &amp; Face Attendance Verification
                  </h2>
                </div>
                <span className="rounded-pill border border-status-success/25 bg-status-success-bg px-3 py-1 text-[11px] font-semibold text-status-success">
                  YOLOv8 + ArcFace Local CPU
                </span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">
                Students enroll their reference face once. Faculty capture a single classroom
                photograph per session to detect faces visually, verify attendance with manual
                review safeguards, and keep department timetables synchronized.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
