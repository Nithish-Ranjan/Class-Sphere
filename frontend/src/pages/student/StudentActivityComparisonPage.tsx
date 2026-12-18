import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, AlertTriangle, BarChart3, Calendar, RefreshCw } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { studentService } from '@/services/studentService';
import { ActivityComparisonResponse, GroupActivityBreakdown } from '@/types';

const ACTIVITY_CATEGORIES = [
  'Attentive',
  'Talking',
  'Phone usage',
  'Other classroom activity',
];

function barColor(category: string): string {
  const lower = category.toLowerCase();
  if (lower.includes('attentive')) return 'bg-status-success';
  if (lower.includes('phone')) return 'bg-status-danger';
  if (lower.includes('talking')) return 'bg-brand-gold';
  return 'bg-brand-amber';
}

const ComparisonBreakdownTable: React.FC<{
  title: string;
  emptyText: string;
  rows: GroupActivityBreakdown[];
}> = ({ title, emptyText, rows }) => (
  <section className="card-surface p-5 space-y-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="font-display text-base font-bold text-ink-primary">{title}</h2>
      <StatusBadge tone="warning">DEMO DATA</StatusBadge>
    </div>

    {rows.length === 0 ? (
      <p className="text-xs text-ink-muted">{emptyText}</p>
    ) : (
      <>
        <div className="space-y-2.5 md:hidden">
          {rows.map((row) => (
            <div
              key={row.group_key}
              className="rounded-control border border-border-subtle bg-surface-elevated/40 p-3 text-xs space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="font-semibold text-ink-primary">{row.label}</p>
                  {row.sublabel && <p className="text-[11px] text-ink-muted">{row.sublabel}</p>}
                </div>
                <span className="font-mono font-semibold text-brand-gold-hover">
                  {row.total_events} total
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 text-[11px] text-ink-secondary">
                {Object.entries(row.category_counts).map(([cat, count]) => (
                  <span key={cat} className="rounded bg-surface px-2 py-0.5 border border-border-subtle">
                    {cat}: <strong>{count}</strong>
                  </span>
                ))}
              </div>
              {row.attentive_share_pct !== null && (
                <div className="space-y-1">
                  <div className="flex justify-between text-[11px] text-ink-muted">
                    <span>Attentive Engagement Share</span>
                    <span className="font-semibold text-status-success">{row.attentive_share_pct}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                    <div
                      className="h-full rounded-full bg-status-success"
                      style={{ width: `${row.attentive_share_pct}%` }}
                    />
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>

        <div className="hidden md:block overflow-x-auto rounded-control border border-border-subtle">
          <table className="min-w-full divide-y divide-border-subtle text-xs">
            <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
              <tr>
                <th className="px-3 py-2.5">Group</th>
                <th className="px-3 py-2.5">Total Events</th>
                <th className="px-3 py-2.5">Attentive</th>
                <th className="px-3 py-2.5">Talking</th>
                <th className="px-3 py-2.5">Phone Usage</th>
                <th className="px-3 py-2.5">Other</th>
                <th className="px-3 py-2.5">Attentive Share</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle bg-surface">
              {rows.map((row) => (
                <tr key={row.group_key}>
                  <td className="px-3 py-2.5">
                    <p className="font-semibold text-ink-primary">{row.label}</p>
                    {row.sublabel && <p className="text-[11px] text-ink-muted">{row.sublabel}</p>}
                  </td>
                  <td className="px-3 py-2.5 font-mono font-semibold text-ink-primary">
                    {row.total_events}
                  </td>
                  <td className="px-3 py-2.5">{row.category_counts['Attentive'] ?? 0}</td>
                  <td className="px-3 py-2.5">{row.category_counts['Talking'] ?? 0}</td>
                  <td className="px-3 py-2.5">{row.category_counts['Phone usage'] ?? 0}</td>
                  <td className="px-3 py-2.5">
                    {row.category_counts['Other classroom activity'] ?? 0}
                  </td>
                  <td className="px-3 py-2.5 w-44">
                    {row.attentive_share_pct !== null ? (
                      <div className="flex items-center gap-2">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-surface-muted">
                          <div
                            className="h-full rounded-full bg-status-success"
                            style={{ width: `${row.attentive_share_pct}%` }}
                          />
                        </div>
                        <span className="font-mono text-[11px] font-semibold text-status-success">
                          {row.attentive_share_pct}%
                        </span>
                      </div>
                    ) : (
                      '—'
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </>
    )}
  </section>
);

export const StudentActivityComparisonPage: React.FC = () => {
  const [data, setData] = useState<ActivityComparisonResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [category, setCategory] = useState('');
  const [subjectName, setSubjectName] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const loadComparison = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await studentService.getActivityComparison({
        category: category || undefined,
        subject_name: subjectName.trim() || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setData(res);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to load activity comparison analytics.'));
    } finally {
      setIsLoading(false);
    }
  }, [category, subjectName, dateFrom, dateTo]);

  useEffect(() => {
    void loadComparison();
  }, [loadComparison]);

  if (isLoading && !data) {
    return <LoadingState label="Computing Student Activity Comparisons..." />;
  }

  if (error && !data) {
    return <ErrorBanner message={error} onRetry={() => void loadComparison()} />;
  }

  const byDate = data?.by_date || [];

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
              Multi-Session Activity Trends
            </span>
            <StatusBadge tone="warning">DEMO DATA — SIMULATED</StatusBadge>
          </div>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Activity Comparison
          </h1>
          <p className="text-xs text-ink-secondary max-w-2xl">
            Compare simulated classroom behaviour trends across dates, sessions, categories, and
            classes.
          </p>
        </div>

        <Link to="/student/activity" className="btn-secondary text-xs self-start">
          <Activity className="h-3.5 w-3.5" />
          Back to Student Activity
        </Link>
      </section>

      <div className="flex items-start gap-3 rounded-card border border-status-warning/35 bg-status-warning-bg p-4 text-xs">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" />
        <div>
          <p className="font-semibold text-ink-primary">DEMO DATA Disclaimer</p>
          <p className="mt-0.5 text-ink-secondary">
            {data?.notice ||
              'All visualizations below use isolated simulated DEMO DATA only and are not biometric or AI face-recognition outputs.'}
          </p>
        </div>
      </div>

      {/* Filters */}
      <section className="card-surface p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="cmp-cat" className="label-text">
              Category
            </label>
            <select
              id="cmp-cat"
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
            <label htmlFor="cmp-subj" className="label-text">
              Subject / Class
            </label>
            <input
              id="cmp-subj"
              type="text"
              value={subjectName}
              onChange={(e) => setSubjectName(e.target.value)}
              placeholder="Filter subject..."
              className="input-control py-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="cmp-from" className="label-text">
              From Date
            </label>
            <input
              id="cmp-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="input-control py-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="cmp-to" className="label-text">
              To Date
            </label>
            <input
              id="cmp-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="input-control py-2 text-xs"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={() => void loadComparison()}
              className="btn-secondary w-full py-2 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Apply Filters
            </button>
          </div>
        </div>
      </section>

      {!data || data.total_records === 0 ? (
        <EmptyState
          icon={<BarChart3 className="h-6 w-6" />}
          title="No activity comparison data found"
          description="Load DEMO DATA samples on the Student Activity page first to compare dates, sessions, and categories."
        />
      ) : (
        <>
          {/* Category-wise & Date-wise Visual Trend */}
          <div className="grid gap-5 lg:grid-cols-2">
            {/* Category-Wise Comparison */}
            <section className="card-surface p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-brand-gold-hover" />
                  <h2 className="font-display text-base font-bold text-ink-primary">
                    Category-Wise Comparison
                  </h2>
                </div>
                <StatusBadge tone="warning">DEMO DATA</StatusBadge>
              </div>

              <div className="space-y-3">
                {data.category_distribution.map((item) => {
                  const pct =
                    item.percentage ??
                    Math.round((item.count / Math.max(data.total_records, 1)) * 100);
                  return (
                    <div key={item.category} className="space-y-1 text-xs">
                      <div className="flex justify-between font-medium">
                        <span className="text-ink-primary">{item.category}</span>
                        <span className="font-mono text-ink-secondary">
                          {item.count} ({pct}%)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface-muted">
                        <div
                          className={`h-full rounded-full ${barColor(item.category)}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            {/* Date-Wise Trend Across Sessions */}
            <section className="card-surface p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4 text-status-success" />
                  <h2 className="font-display text-base font-bold text-ink-primary">
                    Date-Wise Attentive Trend
                  </h2>
                </div>
                <StatusBadge tone="warning">DEMO DATA</StatusBadge>
              </div>

              {byDate.length === 0 ? (
                <p className="text-xs text-ink-muted">No date trend points available.</p>
              ) : (
                <div className="space-y-3">
                  {byDate.map((row) => (
                    <div key={row.group_key} className="space-y-1 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-ink-primary">{row.label}</span>
                        <span className="font-mono text-[11px] text-status-success">
                          {row.attentive_share_pct ?? 0}% attentive ({row.total_events} events)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface-muted">
                        <div
                          className="h-full rounded-full bg-status-success"
                          style={{ width: `${row.attentive_share_pct ?? 0}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <ComparisonBreakdownTable
            title="Date-Wise Historical Summary"
            emptyText="No date-wise activity rows matched your filters."
            rows={byDate}
          />

          <ComparisonBreakdownTable
            title="Session-Wise Comparison"
            emptyText="No session-wise activity rows matched your filters."
            rows={data.by_session}
          />

          <ComparisonBreakdownTable
            title="Class & Subject Historical Summary"
            emptyText="No class/subject rows matched your filters."
            rows={data.by_class_section}
          />
        </>
      )}
    </div>
  );
};
