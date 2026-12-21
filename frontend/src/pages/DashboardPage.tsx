import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  Layers,
  Upload,
  Users,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { dashboardService } from '@/services/dashboardService';
import { DashboardOverview } from '@/types';
import { formatAcademicYear } from '@/utils/formatters';

function formatDateTime(value: string | null): string {
  if (!value) return 'Not yet published';
  return new Date(value).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
}

export const DashboardPage: React.FC = () => {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await dashboardService.getOverview();
      setOverview(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load dashboard overview.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  if (isLoading) {
    return <LoadingState label="Loading HOD overview from database..." />;
  }

  if (error) {
    return <ErrorBanner message={error} onRetry={loadOverview} />;
  }

  if (!overview) {
    return (
      <EmptyState
        icon={<Activity className="h-6 w-6" />}
        title="No dashboard data available"
        description="Department metrics are currently unavailable."
      />
    );
  }

  const publishedCount = overview.timetable_status.published_timetables;
  const totalSections = overview.timetable_status.total_class_sections;
  const publicationPercent =
    totalSections > 0 ? Math.round((publishedCount / totalSections) * 100) : 0;

  return (
    <div className="space-y-8">
      {/* Welcome Header & Quick Action */}
      <section className="card-surface border-t-4 border-t-brand-gold p-6 sm:p-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2.5 mb-3">
              <StatusBadge tone="gold">
                <Building2 className="h-3.5 w-3.5" />
                {overview.department_name} ({overview.department_code})
              </StatusBadge>
              <StatusBadge tone="neutral">
                <Calendar className="h-3.5 w-3.5" />
                AY {formatAcademicYear(overview.current_academic_year)}
              </StatusBadge>
            </div>
            <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
              Welcome back, {overview.hod_name}
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-ink-secondary">
              Monitor department faculty coverage, verify class sections, and publish
              version-controlled timetables directly to assigned instructors.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Link to="/timetables" className="btn-accent px-5 py-3">
              <Upload className="h-4 w-4" />
              <span>Upload Timetable</span>
            </Link>
            <Link to="/faculty" className="btn-secondary px-4 py-3">
              <span>View Faculty</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Core Metric Cards */}
      <section aria-label="Department statistics" className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {/* Total Teachers */}
        <div className="card-surface p-6 flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Total Faculty
              </p>
              <p className="mt-2 font-display text-4xl font-bold text-ink-primary">
                {overview.total_teachers}
              </p>
            </div>
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
              <Users className="h-5 w-5" />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between border-t border-border-subtle pt-3 text-xs text-ink-secondary">
            <span>Active department instructors</span>
            <Link to="/faculty" className="font-semibold text-brand-gold-hover hover:underline">
              Browse directory
            </Link>
          </div>
        </div>

        {/* Classes & Sections */}
        <div className="card-surface p-6 flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Classes &amp; Sections
              </p>
              <p className="mt-2 font-display text-4xl font-bold text-ink-primary">
                {overview.total_classes}{' '}
                <span className="text-lg font-sans font-medium text-ink-secondary">
                  / {overview.total_sections} sections
                </span>
              </p>
            </div>
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-amber-soft text-brand-amber-hover">
              <Layers className="h-5 w-5" />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between border-t border-border-subtle pt-3 text-xs text-ink-secondary">
            <span>Configured academic cohorts</span>
            <Link to="/classes" className="font-semibold text-brand-gold-hover hover:underline">
              Inspect structure
            </Link>
          </div>
        </div>

        {/* Timetable Publication Status */}
        <div className="card-surface p-6 flex flex-col justify-between sm:col-span-2 lg:col-span-1">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Timetable Publication Status
              </p>
              <p className="mt-2 font-display text-2xl font-bold text-ink-primary">
                {overview.timetable_status.status_label}
              </p>
            </div>
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-status-success-bg text-status-success">
              <CheckCircle2 className="h-5 w-5" />
            </div>
          </div>

          <div className="mt-4 space-y-2 border-t border-border-subtle pt-3">
            <div className="flex items-center justify-between text-xs text-ink-secondary">
              <span>Coverage ({publishedCount}/{totalSections} sections)</span>
              <span className="font-semibold text-ink-primary">{publicationPercent}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
              <div
                className="h-full rounded-full bg-brand-gold transition-all duration-300"
                style={{ width: `${publicationPercent}%` }}
              />
            </div>
            <p className="text-[11px] text-ink-muted">
              Versions published: {overview.timetable_status.total_versions_published} • Latest:{' '}
              {formatDateTime(overview.timetable_status.latest_published_at)}
            </p>
          </div>
        </div>
      </section>

      {/* Recent Activity Section */}
      <section className="card-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle pb-4">
          <div>
            <h2 className="font-display text-xl font-bold text-ink-primary">
              Recent Activity
            </h2>
            <p className="text-xs text-ink-secondary">
              Live audit feed of timetable publications and HOD session actions
            </p>
          </div>
          <Link
            to="/timetables"
            className="text-xs font-semibold text-brand-gold-hover hover:underline"
          >
            Open Timetable History
          </Link>
        </div>

        {overview.recent_activity.length === 0 ? (
          <div className="py-10 text-center text-sm text-ink-secondary">
            No recent department activity recorded yet. Upload a timetable to get started.
          </div>
        ) : (
          <ul className="divide-y divide-border-subtle">
            {overview.recent_activity.map((item) => (
              <li
                key={item.id}
                className="flex flex-col gap-1.5 py-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-start gap-3">
                  <span className="mt-1 flex h-2.5 w-2.5 shrink-0 rounded-full bg-brand-amber" />
                  <div>
                    <p className="text-sm font-medium text-ink-primary">{item.summary}</p>
                    <p className="text-xs text-ink-muted">
                      {item.actor_name || 'System'} • {item.action.replace(/_/g, ' ')}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 pl-5 text-xs text-ink-muted sm:pl-0">
                  <Clock className="h-3.5 w-3.5" />
                  <span>{formatDateTime(item.created_at)}</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};
