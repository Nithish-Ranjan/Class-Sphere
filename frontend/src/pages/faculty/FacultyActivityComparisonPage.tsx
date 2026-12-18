import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, BarChart3 } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { facultyPortalService } from '@/services/facultyPortalService';
import { ActivityComparisonResponse, FacultyAssignmentSummary } from '@/types';

const CATEGORIES = [
  'Attentive',
  'Talking',
  'Phone usage',
  'Other classroom activity',
];

export const FacultyActivityComparisonPage: React.FC = () => {
  const [assignments, setAssignments] = useState<FacultyAssignmentSummary[]>([]);
  const [data, setData] = useState<ActivityComparisonResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [classId, setClassId] = useState('');
  const [sectionId, setSectionId] = useState('');
  const [category, setCategory] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const loadComparison = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [assignRes, compRes] = await Promise.all([
        facultyPortalService.getAssignments(),
        facultyPortalService.getActivityComparison({
          class_id: classId ? Number(classId) : undefined,
          section_id: sectionId ? Number(sectionId) : undefined,
          category: category || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
        }),
      ]);
      setAssignments(assignRes);
      setData(compRes);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load simulated comparison analytics.'));
    } finally {
      setIsLoading(false);
    }
  }, [classId, sectionId, category, dateFrom, dateTo]);

  useEffect(() => {
    void loadComparison();
  }, [loadComparison]);

  const classOptions = useMemo(() => {
    const map = new Map<number, string>();
    assignments.forEach((a) => map.set(a.class_id, `${a.class_code} — ${a.class_name}`));
    return Array.from(map.entries());
  }, [assignments]);

  const sectionOptions = useMemo(() => {
    const map = new Map<number, string>();
    assignments
      .filter((a) => !classId || String(a.class_id) === classId)
      .forEach((a) => map.set(a.section_id, a.section_name));
    return Array.from(map.entries());
  }, [assignments, classId]);

  if (isLoading) return <LoadingState label="Loading simulated activity comparison..." />;
  if (error || !data) {
    return (
      <ErrorBanner
        message={error || 'Comparison data unavailable.'}
        onRetry={() => void loadComparison()}
      />
    );
  }

  const maxCatCount = Math.max(
    1,
    ...data.category_distribution.map((c) => c.count)
  );

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-2">
        <div>
          <StatusBadge tone="warning">DEMO DATA — SIMULATED COMPARISON</StatusBadge>
        </div>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
          Simulated Activity Comparison
        </h1>
        <p className="text-sm text-ink-secondary">
          Compare simulated demonstration activity records across your assigned classes,
          sections, sessions, and students. Does not reflect real student behaviour.
        </p>
      </section>

      <div className="flex items-start gap-2.5 rounded-card border border-status-warning/35 bg-status-warning-bg px-4 py-3 text-xs text-status-warning">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          <strong>DEMO DATA — SIMULATED:</strong> All charts and summary tables below come
          exclusively from the simulated demonstration dataset. Percentages are withheld when
          sample counts are too small to be meaningful.
        </span>
      </div>

      {/* Filter Bar */}
      <section className="card-surface p-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label htmlFor="comp-class" className="label-text">Assigned Class</label>
          <select
            id="comp-class"
            value={classId}
            onChange={(e) => {
              setClassId(e.target.value);
              setSectionId('');
            }}
            className="select-control py-1.5 text-xs"
          >
            <option value="">All Assigned Classes</option>
            {classOptions.map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="comp-sec" className="label-text">Section</label>
          <select
            id="comp-sec"
            value={sectionId}
            onChange={(e) => setSectionId(e.target.value)}
            className="select-control py-1.5 text-xs"
          >
            <option value="">All Assigned Sections</option>
            {sectionOptions.map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="comp-cat" className="label-text">Category</label>
          <select
            id="comp-cat"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="select-control py-1.5 text-xs"
          >
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="comp-from" className="label-text">From Date</label>
          <input
            id="comp-from"
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="input-control py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="comp-to" className="label-text">To Date</label>
          <input
            id="comp-to"
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="input-control py-1.5 text-xs"
          />
        </div>
      </section>

      {data.total_records === 0 ? (
        <EmptyState
          icon={<BarChart3 className="h-6 w-6" />}
          title="No simulated records available to compare"
          description="Open Student Activity to load simulated demonstration samples for your assigned classes, or broaden your filters."
        />
      ) : (
        <>
          {/* Bar Chart: Simulated Category Distribution */}
          <section className="card-surface p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-3">
              <h2 className="font-display text-lg font-bold text-ink-primary">
                Simulated Category Distribution (n = {data.total_records})
              </h2>
              {data.insufficient_data_for_percentages && (
                <StatusBadge tone="warning">
                  Sample size &lt; 5 — percentages omitted
                </StatusBadge>
              )}
            </div>

            <div className="space-y-3">
              {data.category_distribution.map((cat) => {
                const widthPct = Math.round((cat.count / maxCatCount) * 100);
                return (
                  <div key={cat.category} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-ink-primary">{cat.category}</span>
                      <span className="font-mono text-ink-secondary">
                        {cat.count} event(s)
                        {cat.percentage !== null ? ` (${cat.percentage}%)` : ''}
                      </span>
                    </div>
                    <div className="h-3 w-full rounded-full bg-surface-muted overflow-hidden">
                      <div
                        className="h-full rounded-full bg-brand-gold transition-all"
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Class & Session Comparison Summaries */}
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="card-surface p-6 space-y-3">
              <h2 className="font-display text-lg font-bold text-ink-primary">
                By Class &amp; Section (Demo)
              </h2>
              <div className="overflow-x-auto rounded-control border border-border-subtle">
                <table className="min-w-full divide-y divide-border-subtle text-xs">
                  <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                    <tr>
                      <th className="px-3 py-2">Class / Section</th>
                      <th className="px-3 py-2 text-right">Events</th>
                      <th className="px-3 py-2 text-right">Attentive</th>
                      <th className="px-3 py-2 text-right">Talking / Phone</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle bg-surface">
                    {data.by_class_section.map((g) => (
                      <tr key={g.group_key}>
                        <td className="px-3 py-2 font-medium text-ink-primary">{g.label}</td>
                        <td className="px-3 py-2 text-right font-mono">{g.total_events}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {g.category_counts['Attentive'] || 0}
                          {g.attentive_share_pct !== null ? ` (${g.attentive_share_pct}%)` : ''}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {(g.category_counts['Talking'] || 0) +
                            (g.category_counts['Phone usage'] || 0)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="card-surface p-6 space-y-3">
              <h2 className="font-display text-lg font-bold text-ink-primary">
                By Demo Session
              </h2>
              <div className="overflow-x-auto rounded-control border border-border-subtle">
                <table className="min-w-full divide-y divide-border-subtle text-xs">
                  <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                    <tr>
                      <th className="px-3 py-2">Session</th>
                      <th className="px-3 py-2 text-right">Events</th>
                      <th className="px-3 py-2 text-right">Attentive</th>
                      <th className="px-3 py-2 text-right">Phone Usage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle bg-surface">
                    {data.by_session.map((g) => (
                      <tr key={g.group_key}>
                        <td className="px-3 py-2">
                          <p className="font-medium text-ink-primary">{g.label}</p>
                          <p className="text-[11px] text-ink-muted">{g.sublabel}</p>
                        </td>
                        <td className="px-3 py-2 text-right font-mono">{g.total_events}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {g.category_counts['Attentive'] || 0}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {g.category_counts['Phone usage'] || 0}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>

          {/* Student Breakdown Table */}
          <section className="card-surface p-6 space-y-3">
            <h2 className="font-display text-lg font-bold text-ink-primary">
              By Student (Simulated Summary Only)
            </h2>
            <div className="overflow-x-auto rounded-control border border-border-subtle">
              <table className="min-w-full divide-y divide-border-subtle text-xs">
                <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                  <tr>
                    <th className="px-3 py-2">Student</th>
                    <th className="px-3 py-2 text-right">Total</th>
                    <th className="px-3 py-2 text-right">Attentive</th>
                    <th className="px-3 py-2 text-right">Talking</th>
                    <th className="px-3 py-2 text-right">Phone usage</th>
                    <th className="px-3 py-2 text-right">Other</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle bg-surface">
                  {data.by_student.map((g) => (
                    <tr key={g.group_key}>
                      <td className="px-3 py-2">
                        <p className="font-medium text-ink-primary">{g.label}</p>
                        <p className="text-[11px] text-ink-muted">{g.sublabel}</p>
                      </td>
                      <td className="px-3 py-2 text-right font-mono font-semibold">
                        {g.total_events}
                      </td>
                      <td className="px-3 py-2 text-right font-mono">
                        {g.category_counts['Attentive'] || 0}
                      </td>
                      <td className="px-3 py-2 text-right font-mono">
                        {g.category_counts['Talking'] || 0}
                      </td>
                      <td className="px-3 py-2 text-right font-mono">
                        {g.category_counts['Phone usage'] || 0}
                      </td>
                      <td className="px-3 py-2 text-right font-mono">
                        {g.category_counts['Other classroom activity'] || 0}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
};
