import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Clock,
  RefreshCw,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { studentService } from '@/services/studentService';
import { StudentActivityResponse } from '@/types';

const ACTIVITY_CATEGORIES = [
  'Attentive',
  'Talking',
  'Phone usage',
  'Other classroom activity',
];

function categoryTone(category: string): 'success' | 'warning' | 'danger' | 'info' {
  const lower = category.toLowerCase();
  if (lower.includes('attentive')) return 'success';
  if (lower.includes('phone')) return 'danger';
  if (lower.includes('talking')) return 'warning';
  return 'info';
}

export const StudentActivityPage: React.FC = () => {
  const [data, setData] = useState<StudentActivityResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);

  const [category, setCategory] = useState('');
  const [subjectName, setSubjectName] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [busyAction, setBusyAction] = useState<'seed' | 'reset' | null>(null);
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);

  const loadActivity = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await studentService.getActivity({
        category: category || undefined,
        subject_name: subjectName.trim() || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setData(res);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to load student activity records.'));
    } finally {
      setIsLoading(false);
    }
  }, [category, subjectName, dateFrom, dateTo]);

  useEffect(() => {
    void loadActivity();
  }, [loadActivity]);

  const handleSeedDemo = async () => {
    setBusyAction('seed');
    setBanner(null);
    try {
      const res = await studentService.seedDemoActivity();
      setBanner({ tone: 'success', text: res.message });
      await loadActivity();
    } catch (err) {
      setBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to seed demonstration activity data.'),
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleConfirmResetDemo = async () => {
    setBusyAction('reset');
    setBanner(null);
    try {
      const res = await studentService.resetDemoActivity();
      setConfirmResetOpen(false);
      setBanner({
        tone: 'success',
        text: `Cleared ${res.deleted} simulated DEMO DATA activity record(s). Genuine records remain untouched.`,
      });
      await loadActivity();
    } catch (err) {
      setBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to reset demonstration activity data.'),
      });
    } finally {
      setBusyAction(null);
    }
  };

  if (isLoading && !data) {
    return <LoadingState label="Loading Student Activity records..." />;
  }

  if (error && !data) {
    return <ErrorBanner message={error} onRetry={() => void loadActivity()} />;
  }

  return (
    <div className="space-y-6">
      {/* Header + Explicit Demo Notice */}
      <section className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
              Classroom Behaviour &amp; Engagement Log
            </span>
            <StatusBadge tone="warning">DEMO DATA — SIMULATED</StatusBadge>
          </div>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Student Activity
          </h1>
          <p className="text-xs text-ink-secondary max-w-2xl">
            Detailed classroom activity history organized by behaviour category, date, and class
            session. Simulated demonstration records are clearly tagged and strictly separated from
            attendance and face recognition records.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link to="/student/activity-comparison" className="btn-secondary text-xs">
            <BarChart3 className="h-3.5 w-3.5" />
            Activity Comparison
          </Link>
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => void handleSeedDemo()}
            className="btn-primary text-xs"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {busyAction === 'seed' ? 'Seeding...' : 'Load Demo Samples'}
          </button>
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => setConfirmResetOpen(true)}
            className="btn-secondary text-xs text-status-danger"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Demo Data
          </button>
        </div>
      </section>

      {/* Notice Banner */}
      <div className="flex items-start gap-3 rounded-card border border-status-warning/35 bg-status-warning-bg p-4 text-xs">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" />
        <div className="space-y-1">
          <p className="font-semibold text-ink-primary">DEMO DATA Notice</p>
          <p className="text-ink-secondary">
            {data?.notice ||
              'Simulated demonstration records labeled DEMO DATA only — not produced by live CCTV feeds or face recognition inference.'}
          </p>
          {data && (
            <p className="text-[11px] font-medium text-ink-muted">
              Showing {data.total} record(s): {data.demo_count} DEMO DATA simulated record(s) and{' '}
              {data.genuine_count} genuine preserved record(s).
            </p>
          )}
        </div>
      </div>

      {banner && (
        <div
          role={banner.tone === 'error' ? 'alert' : 'status'}
          className={`rounded-control border px-4 py-2.5 text-xs font-medium ${
            banner.tone === 'success'
              ? 'border-status-success/30 bg-status-success-bg text-status-success'
              : 'border-status-danger/30 bg-status-danger-bg text-status-danger'
          }`}
        >
          {banner.text}
        </div>
      )}

      {/* Summary Cards: Category + Date + Class */}
      {data && (
        <div className="grid gap-4 lg:grid-cols-3">
          {/* Category Summary */}
          <section className="card-surface p-4 space-y-3">
            <h2 className="font-display text-sm font-bold text-ink-primary">
              Category Summary
            </h2>
            {data.category_summary.length === 0 ? (
              <p className="text-xs text-ink-muted">No recorded categories yet.</p>
            ) : (
              <div className="space-y-2">
                {data.category_summary.map((cat) => (
                  <div
                    key={cat.category}
                    className="flex items-center justify-between rounded-control bg-surface-elevated/60 px-3 py-2 text-xs"
                  >
                    <StatusBadge tone={categoryTone(cat.category)}>{cat.category}</StatusBadge>
                    <span className="font-semibold text-ink-primary">
                      {cat.count} event(s)
                      {cat.percentage !== null ? ` (${cat.percentage}%)` : ''}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Date-Wise Summary */}
          <section className="card-surface p-4 space-y-3">
            <h2 className="font-display text-sm font-bold text-ink-primary">Date-Wise Activity</h2>
            {data.by_date.length === 0 ? (
              <p className="text-xs text-ink-muted">No date breakdown available.</p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {data.by_date.map((row) => (
                  <div
                    key={row.group_key}
                    className="flex items-center justify-between rounded-control bg-surface-elevated/60 px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-ink-primary">{row.label}</p>
                      <p className="text-[11px] text-ink-muted">
                        Attentive share:{' '}
                        {row.attentive_share_pct !== null ? `${row.attentive_share_pct}%` : '—'}
                      </p>
                    </div>
                    <span className="font-mono font-semibold text-brand-gold-hover">
                      {row.total_events}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Class-Wise Summary */}
          <section className="card-surface p-4 space-y-3">
            <h2 className="font-display text-sm font-bold text-ink-primary">
              Class &amp; Subject Summary
            </h2>
            {data.by_class.length === 0 ? (
              <p className="text-xs text-ink-muted">No class/subject breakdown available.</p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {data.by_class.map((row) => (
                  <div
                    key={row.group_key}
                    className="flex items-center justify-between rounded-control bg-surface-elevated/60 px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-ink-primary">{row.label}</p>
                      {row.sublabel && <p className="text-[11px] text-ink-muted">{row.sublabel}</p>}
                    </div>
                    <span className="font-semibold text-ink-primary">
                      {row.total_events} event(s)
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {/* Filters */}
      <section className="card-surface p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="act-cat" className="label-text">
              Category
            </label>
            <select
              id="act-cat"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="select-control py-2 text-xs"
            >
              <option value="">All Categories</option>
              {ACTIVITY_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="act-subj" className="label-text">
              Subject / Class
            </label>
            <input
              id="act-subj"
              type="text"
              value={subjectName}
              onChange={(e) => setSubjectName(e.target.value)}
              placeholder="e.g. Data Structures"
              className="input-control py-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="act-from" className="label-text">
              From Date
            </label>
            <input
              id="act-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="input-control py-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="act-to" className="label-text">
              To Date
            </label>
            <input
              id="act-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="input-control py-2 text-xs"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={() => void loadActivity()}
              className="btn-secondary w-full py-2 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
          </div>
        </div>
      </section>

      {/* Activity Timeline / Table */}
      <section className="card-surface p-5 space-y-4">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-brand-gold-hover" />
          <h2 className="font-display text-base font-bold text-ink-primary">
            Recorded Activity History ({data?.items.length ?? 0})
          </h2>
        </div>

        {!data || data.items.length === 0 ? (
          <EmptyState
            icon={<Activity className="h-6 w-6" />}
            title="No student activity records found"
            description="Click 'Load Demo Samples' above to generate idempotent DEMO DATA records across sessions and dates."
          />
        ) : (
          <>
            {/* Mobile Cards */}
            <div className="space-y-2.5 md:hidden">
              {data.items.map((item) => (
                <article
                  key={item.id}
                  className="rounded-control border border-border-subtle bg-surface-elevated/40 p-3.5 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <StatusBadge tone={categoryTone(item.activity_category)}>
                      {item.activity_category}
                    </StatusBadge>
                    <StatusBadge tone={item.is_simulated ? 'warning' : 'success'}>
                      {item.is_simulated ? 'DEMO DATA' : 'GENUINE'}
                    </StatusBadge>
                  </div>
                  <p className="font-semibold text-ink-primary">
                    {item.subject_name} • {item.session_label}
                  </p>
                  <p className="text-[11px] text-ink-secondary">{item.activity_summary}</p>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-2 text-[11px] text-ink-muted">
                    <span>
                      {item.class_code} ({item.section_name})
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {item.duration_minutes ? `${item.duration_minutes}m • ` : ''}
                      {item.event_count ?? 1} count • {new Date(item.recorded_at).toLocaleString()}
                    </span>
                  </div>
                </article>
              ))}
            </div>

            {/* Desktop Table */}
            <div className="hidden md:block overflow-x-auto rounded-control border border-border-subtle">
              <table className="min-w-full divide-y divide-border-subtle text-xs">
                <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                  <tr>
                    <th className="px-3 py-2.5">Date &amp; Time</th>
                    <th className="px-3 py-2.5">Class / Session</th>
                    <th className="px-3 py-2.5">Category</th>
                    <th className="px-3 py-2.5">Duration / Count</th>
                    <th className="px-3 py-2.5">Summary</th>
                    <th className="px-3 py-2.5">Source Tag</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle bg-surface">
                  {data.items.map((item) => (
                    <tr key={item.id}>
                      <td className="px-3 py-2.5 whitespace-nowrap font-mono text-[11px] text-ink-secondary">
                        {new Date(item.recorded_at).toLocaleString()}
                      </td>
                      <td className="px-3 py-2.5">
                        <p className="font-semibold text-ink-primary">{item.subject_name}</p>
                        <p className="text-[11px] text-ink-muted">
                          {item.class_code} {item.section_name} • {item.session_label}
                        </p>
                      </td>
                      <td className="px-3 py-2.5 whitespace-nowrap">
                        <StatusBadge tone={categoryTone(item.activity_category)}>
                          {item.activity_category}
                        </StatusBadge>
                      </td>
                      <td className="px-3 py-2.5 whitespace-nowrap text-ink-secondary">
                        {item.duration_minutes ? `${item.duration_minutes} mins` : '—'} •{' '}
                        {item.event_count ?? 1} count
                      </td>
                      <td className="px-3 py-2.5 max-w-xs text-ink-secondary">
                        {item.activity_summary}
                      </td>
                      <td className="px-3 py-2.5 whitespace-nowrap">
                        <StatusBadge tone={item.is_simulated ? 'warning' : 'success'}>
                          {item.is_simulated ? 'DEMO DATA' : 'GENUINE'}
                        </StatusBadge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      {/* Controlled Reset Demo Confirmation */}
      {confirmResetOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="reset-demo-title"
        >
          <div className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4">
            <h3 id="reset-demo-title" className="font-display text-lg font-bold text-ink-primary">
              Reset Simulated Demo Activity Data?
            </h3>
            <p className="text-xs leading-relaxed text-ink-secondary">
              This deletes only your simulated <strong className="text-ink-primary">DEMO DATA</strong>{' '}
              records from Student Activity and Activity Comparison. Genuine activity records,
              attendance history, and face enrollment remain strictly untouched.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => setConfirmResetOpen(false)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void handleConfirmResetDemo()}
                className="rounded-control bg-status-danger px-3.5 py-2 text-xs font-semibold text-white hover:opacity-95"
              >
                {busyAction === 'reset' ? 'Resetting...' : 'Reset Demo Data Only'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
