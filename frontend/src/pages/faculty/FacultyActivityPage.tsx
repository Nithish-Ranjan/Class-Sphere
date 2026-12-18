import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, AlertTriangle, FlaskConical, RefreshCw, Trash2 } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { facultyPortalService } from '@/services/facultyPortalService';
import { FacultyAssignmentSummary, SimulatedActivityListResponse } from '@/types';

const CATEGORIES = [
  'Attentive',
  'Talking',
  'Phone usage',
  'Other classroom activity',
];

function categoryTone(cat: string): 'success' | 'warning' | 'danger' | 'neutral' {
  if (cat === 'Attentive') return 'success';
  if (cat === 'Phone usage') return 'danger';
  if (cat === 'Talking') return 'warning';
  return 'neutral';
}

export const FacultyActivityPage: React.FC = () => {
  const [assignments, setAssignments] = useState<FacultyAssignmentSummary[]>([]);
  const [data, setData] = useState<SimulatedActivityListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [isMutating, setIsMutating] = useState(false);

  const [classId, setClassId] = useState('');
  const [sectionId, setSectionId] = useState('');
  const [studentFilter, setStudentFilter] = useState('');
  const [category, setCategory] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const loadActivity = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [assignRes, actRes] = await Promise.all([
        facultyPortalService.getAssignments(),
        facultyPortalService.listDemoActivity({
          class_id: classId ? Number(classId) : undefined,
          section_id: sectionId ? Number(sectionId) : undefined,
          category: category || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
        }),
      ]);
      setAssignments(assignRes);
      setData(actRes);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load simulated activity records.'));
    } finally {
      setIsLoading(false);
    }
  }, [classId, sectionId, category, dateFrom, dateTo]);

  useEffect(() => {
    void loadActivity();
  }, [loadActivity]);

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

  const visibleItems = useMemo(() => {
    if (!data) return [];
    const q = studentFilter.trim().toLowerCase();
    if (!q) return data.items;
    return data.items.filter(
      (item) =>
        item.student_name.toLowerCase().includes(q) ||
        item.student_code.toLowerCase().includes(q)
    );
  }, [data, studentFilter]);

  const handleGenerateDemo = async () => {
    setIsMutating(true);
    setActionMsg(null);
    try {
      const res = await facultyPortalService.generateDemoActivity();
      setActionMsg(res.message);
      await loadActivity();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to generate demo activity dataset.'));
    } finally {
      setIsMutating(false);
    }
  };

  const handleClearDemo = async () => {
    setIsMutating(true);
    setActionMsg(null);
    try {
      const res = await facultyPortalService.clearDemoActivity();
      setActionMsg(`Cleared ${res.deleted} simulated demonstration record(s).`);
      await loadActivity();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to clear demo records.'));
    } finally {
      setIsMutating(false);
    }
  };

  if (isLoading) return <LoadingState label="Loading simulated demonstration activity..." />;
  if (error) return <ErrorBanner message={error} onRetry={() => void loadActivity()} />;

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <StatusBadge tone="warning">DEMO DATA — SIMULATED</StatusBadge>
          </div>
          <h1 className="mt-2 font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Student Activity (Demonstration Dataset)
          </h1>
          <p className="text-sm text-ink-secondary">
            Displays simulated classroom behaviour samples for demonstration purposes only.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={isMutating}
            onClick={() => void handleGenerateDemo()}
            className="btn-primary text-xs"
          >
            <FlaskConical className="h-4 w-4" />
            Load Demo Samples
          </button>
          {(data?.total || 0) > 0 && (
            <button
              type="button"
              disabled={isMutating}
              onClick={() => void handleClearDemo()}
              className="btn-secondary text-xs"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear Demo Data
            </button>
          )}
        </div>
      </section>

      {/* Mandatory Future-Scope / Non-CCTV Disclosure */}
      <div className="flex items-start gap-2.5 rounded-card border border-status-warning/35 bg-status-warning-bg px-4 py-3.5 text-xs text-status-warning">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <div>
          <strong>DEMO DATA — SIMULATED:</strong> Actual CCTV-based classroom monitoring is
          future scope. Class Sphere does <strong>not</strong> currently analyze classroom cameras
          or mix these simulated records with official attendance records.
        </div>
      </div>

      {actionMsg && (
        <div className="rounded-control border border-status-info/30 bg-status-info-bg px-4 py-2.5 text-xs font-medium text-status-info">
          {actionMsg}
        </div>
      )}

      {/* Filters */}
      <section className="card-surface p-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div>
          <label htmlFor="act-class-filter" className="label-text">Assigned Class</label>
          <select
            id="act-class-filter"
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
          <label htmlFor="act-sec-filter" className="label-text">Section</label>
          <select
            id="act-sec-filter"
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
          <label htmlFor="act-student-filter" className="label-text">Student Name / ID</label>
          <input
            id="act-student-filter"
            type="text"
            placeholder="Filter student..."
            value={studentFilter}
            onChange={(e) => setStudentFilter(e.target.value)}
            className="input-control py-1.5 text-xs"
          />
        </div>

        <div>
          <label htmlFor="act-cat-filter" className="label-text">Category</label>
          <select
            id="act-cat-filter"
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
          <label htmlFor="act-from-filter" className="label-text">From Date</label>
          <input
            id="act-from-filter"
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="input-control py-1.5 text-xs"
          />
        </div>

        <div>
          <label htmlFor="act-to-filter" className="label-text">To Date</label>
          <input
            id="act-to-filter"
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="input-control py-1.5 text-xs"
          />
        </div>
      </section>

      {/* Records Table */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-border-subtle pb-3">
          <h2 className="font-display text-lg font-bold text-ink-primary">
            Simulated Activity Log ({visibleItems.length})
          </h2>
          <button
            type="button"
            onClick={() => void loadActivity()}
            className="btn-ghost px-2.5 py-1 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        {visibleItems.length === 0 ? (
          <EmptyState
            icon={<Activity className="h-6 w-6" />}
            title="No simulated activity samples found"
            description="Click 'Load Demo Samples' above (requires registered students in your assigned classes) or clear your filters."
          />
        ) : (
          <>
            <div className="space-y-2.5 md:hidden">
              {visibleItems.map((item) => (
                <article
                  key={item.id}
                  className="rounded-control border border-border-subtle bg-surface-elevated/40 p-3.5 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-ink-primary">{item.student_name}</p>
                      <p className="font-mono text-[11px] text-ink-muted">{item.student_code}</p>
                    </div>
                    <div className="flex flex-col items-end gap-1">
                      <StatusBadge tone={categoryTone(item.activity_category)}>
                        {item.activity_category}
                      </StatusBadge>
                      <span className="text-[10px] font-semibold uppercase text-status-warning">
                        SIMULATED
                      </span>
                    </div>
                  </div>
                  <p className="font-medium text-ink-secondary">
                    {item.class_code} • {item.section_name} • {item.session_label}
                  </p>
                  <p className="text-ink-secondary">{item.activity_summary}</p>
                  <p className="font-mono text-[11px] text-ink-muted">
                    {new Date(item.recorded_at).toLocaleString()}
                  </p>
                </article>
              ))}
            </div>

            <div className="hidden md:block overflow-x-auto rounded-control border border-border-subtle">
            <table className="min-w-full divide-y divide-border-subtle text-xs">
              <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                <tr>
                  <th className="px-3 py-2.5">Student</th>
                  <th className="px-3 py-2.5">Class &amp; Session</th>
                  <th className="px-3 py-2.5">Simulated Category</th>
                  <th className="px-3 py-2.5">Summary</th>
                  <th className="px-3 py-2.5">Demo Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle bg-surface">
                {visibleItems.map((item) => (
                  <tr key={item.id}>
                    <td className="px-3 py-2.5">
                      <p className="font-semibold text-ink-primary">{item.student_name}</p>
                      <p className="font-mono text-[11px] text-ink-muted">{item.student_code}</p>
                    </td>
                    <td className="px-3 py-2.5">
                      <p className="font-medium text-ink-primary">
                        {item.class_code} • {item.section_name}
                      </p>
                      <p className="text-[11px] text-ink-secondary">{item.session_label}</p>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap space-y-1">
                      <StatusBadge tone={categoryTone(item.activity_category)}>
                        {item.activity_category}
                      </StatusBadge>
                      <p className="text-[10px] font-semibold uppercase text-status-warning">
                        SIMULATED
                      </p>
                    </td>
                    <td className="px-3 py-2.5 text-ink-secondary max-w-xs">
                      {item.activity_summary}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-ink-muted whitespace-nowrap">
                      {new Date(item.recorded_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </>
        )}
      </section>
    </div>
  );
};
