import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  BookOpen,
  Check,
  CheckCircle2,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
  Table2,
  Trash2,
} from 'lucide-react';
import { StatusBadge } from '@/components/common/StatusBadge';
import {
  ActivityType,
  ExtractionMetadata,
  RecipientTeacher,
  SubjectStaffMappingItem,
  Teacher,
  TimetableEntry,
} from '@/types';

const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
];

const ACTIVITY_TYPES: { value: ActivityType; label: string }[] = [
  { value: 'lecture', label: 'Lecture' },
  { value: 'lab', label: 'Lab' },
  { value: 'tutorial', label: 'Tutorial' },
  { value: 'activity', label: 'Activity' },
  { value: 'proctoring', label: 'Proctoring' },
  { value: 'other', label: 'Other' },
];

type WorkspaceTab = 'structured' | 'batches' | 'mappings';

interface TimetableVerificationWorkspaceProps {
  file: File;
  entries: TimetableEntry[];
  extractionMetadata: ExtractionMetadata | null;
  subjectStaffMappings: SubjectStaffMappingItem[];
  suggestedTeachers: RecipientTeacher[];
  departmentTeachers: Teacher[];
  isDirty: boolean;
  isRevalidating: boolean;
  onUpdateEntry: (index: number, patch: Partial<TimetableEntry>) => void;
  onUpdateMapping: (index: number, patch: Partial<SubjectStaffMappingItem>) => void;
  onAddEntry: () => void;
  onRemoveEntry: (index: number) => void;
  onRevalidate: () => void;
}

export const TimetableVerificationWorkspace: React.FC<
  TimetableVerificationWorkspaceProps
> = ({
  file,
  entries,
  extractionMetadata,
  subjectStaffMappings,
  suggestedTeachers,
  departmentTeachers,
  isDirty,
  isRevalidating,
  onUpdateEntry,
  onUpdateMapping,
  onAddEntry,
  onRemoveEntry,
  onRevalidate,
}) => {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('structured');
  const [selectedBatchFilter, setSelectedBatchFilter] = useState<string>('ALL_VIEW');

  useEffect(() => {
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [file]);

  const isPdf =
    file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');

  const detectedBatches = useMemo(() => {
    const set = new Set<string>(extractionMetadata?.batches_detected || []);
    for (const entry of entries) {
      const b = (entry.batch || '').trim().toUpperCase();
      if (b && b !== 'ALL') set.add(b);
    }
    return Array.from(set).sort();
  }, [entries, extractionMetadata?.batches_detected]);

  const teacherSuggestions = useMemo(() => {
    const map = new Map<string, string>();
    for (const t of suggestedTeachers) {
      map.set(t.full_name, `${t.full_name} (Assigned)`);
    }
    for (const t of departmentTeachers) {
      if (!map.has(t.full_name)) {
        map.set(t.full_name, t.full_name);
      }
    }
    return Array.from(map.entries());
  }, [suggestedTeachers, departmentTeachers]);

  const unconfirmedMappingCount = useMemo(
    () =>
      subjectStaffMappings.filter(
        (m) => m.match_status !== 'matched_assigned' && !m.confirmed
      ).length,
    [subjectStaffMappings]
  );

  return (
    <section
      aria-label="Timetable preview and correction workspace"
      className="card-surface p-6 space-y-5"
    >
      <div className="flex flex-col gap-3 border-b border-border-subtle pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="font-display text-xl font-bold text-ink-primary">
            Side-by-Side Preview &amp; Batch Verification Workspace
          </h3>
          <p className="text-xs text-ink-secondary">
            Inspect the original uploaded schedule alongside structured slots, parallel
            batch lab rotations, and subject-staff mappings. Confirm or edit any
            uncertain details, then re-verify.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onAddEntry}
            disabled={isRevalidating}
            className="btn-secondary px-3.5 py-2 text-xs"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Slot
          </button>
          <button
            type="button"
            onClick={onRevalidate}
            disabled={isRevalidating}
            className="btn-primary px-4 py-2 text-xs"
          >
            {isRevalidating ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" />
            )}
            <span>{isRevalidating ? 'Validating...' : 'Re-Verify Schedule'}</span>
          </button>
        </div>
      </div>

      {/* Gemini Extraction Summary Banner */}
      {extractionMetadata && (
        <div className="rounded-control border border-brand-gold/25 bg-brand-soft/45 px-4 py-3 text-xs space-y-1.5">
          <div className="flex flex-wrap items-center gap-2 font-semibold text-brand-gold-hover">
            <Sparkles className="h-3.5 w-3.5" />
            <span>AI Reading Summary ({extractionMetadata.model})</span>
            {extractionMetadata.detected_title && (
              <StatusBadge tone="neutral">
                {extractionMetadata.detected_title}
              </StatusBadge>
            )}
            {extractionMetadata.header_classroom && (
              <StatusBadge tone="gold">
                Header Classroom: {extractionMetadata.header_classroom}
              </StatusBadge>
            )}
            {detectedBatches.length > 0 && (
              <StatusBadge tone="info">
                Batches: {detectedBatches.join(', ')}
              </StatusBadge>
            )}
          </div>
          {extractionMetadata.extraction_notes && (
            <p className="text-ink-secondary">{extractionMetadata.extraction_notes}</p>
          )}
          {extractionMetadata.unreadable_regions.length > 0 && (
            <p className="font-medium text-status-warning">
              Unreadable / low-confidence regions:{' '}
              {extractionMetadata.unreadable_regions.join(' • ')}
            </p>
          )}
        </div>
      )}

      {/* Side-by-Side Original File & Workspace Tabs */}
      <div className="grid gap-6 xl:grid-cols-12">
        {/* Left: Original File Preview */}
        <div className="xl:col-span-5 space-y-2.5">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Original Uploaded Timetable
            </h4>
            <span className="truncate max-w-[220px] font-mono text-[11px] text-ink-secondary">
              {file.name}
            </span>
          </div>
          <div className="overflow-hidden rounded-control border border-border-subtle bg-surface-elevated/40">
            {previewUrl &&
              (isPdf ? (
                <iframe
                  title={`Original ${file.name}`}
                  src={previewUrl}
                  className="h-[520px] w-full"
                />
              ) : (
                <img
                  src={previewUrl}
                  alt={`Original ${file.name}`}
                  className="max-h-[560px] w-full object-contain p-2"
                />
              ))}
          </div>
        </div>

        {/* Right: Structured Table / Batch View / Subject-Staff Mapping */}
        <div className="xl:col-span-7 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div
              role="tablist"
              aria-label="Timetable inspection views"
              className="inline-flex flex-wrap rounded-control border border-border-subtle bg-surface-elevated p-1 gap-1"
            >
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'structured'}
                onClick={() => setActiveTab('structured')}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                  activeTab === 'structured'
                    ? 'bg-surface text-ink-primary shadow-sm'
                    : 'text-ink-secondary hover:text-ink-primary'
                }`}
              >
                <Table2 className="h-3.5 w-3.5" />
                Structured Table ({entries.length})
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'batches'}
                onClick={() => setActiveTab('batches')}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                  activeTab === 'batches'
                    ? 'bg-surface text-ink-primary shadow-sm'
                    : 'text-ink-secondary hover:text-ink-primary'
                }`}
              >
                <Layers className="h-3.5 w-3.5" />
                Batch-Wise Schedule
                {detectedBatches.length > 0 && ` (${detectedBatches.length})`}
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'mappings'}
                onClick={() => setActiveTab('mappings')}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                  activeTab === 'mappings'
                    ? 'bg-surface text-ink-primary shadow-sm'
                    : 'text-ink-secondary hover:text-ink-primary'
                }`}
              >
                <BookOpen className="h-3.5 w-3.5" />
                Subject &amp; Staff Mapping ({subjectStaffMappings.length})
                {unconfirmedMappingCount > 0 && (
                  <span className="ml-1 rounded-pill bg-status-warning-bg px-1.5 py-0.5 text-[10px] font-bold text-status-warning">
                    {unconfirmedMappingCount}
                  </span>
                )}
              </button>
            </div>

            {isDirty && (
              <span className="text-xs font-semibold text-status-warning">
                Unsaved edits — click Re-Verify Schedule
              </span>
            )}
          </div>

          <datalist id="assigned-teacher-suggestions">
            {teacherSuggestions.map(([name, label]) => (
              <option key={name} value={name}>
                {label}
              </option>
            ))}
          </datalist>

          {activeTab === 'structured' && (
            <>
              {entries.length === 0 ? (
                <div className="rounded-control border border-dashed border-border-strong bg-surface-elevated/40 px-5 py-10 text-center text-sm text-ink-secondary">
                  No schedule slots extracted yet. Click <strong>Add Slot</strong> to add
                  timetable rows manually.
                </div>
              ) : (
                <div className="overflow-x-auto rounded-control border border-border-subtle">
                  <table className="min-w-full divide-y divide-border-subtle text-xs">
                    <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                      <tr>
                        <th className="px-2 py-2.5">#</th>
                        <th className="px-2 py-2.5">Day</th>
                        <th className="px-2 py-2.5">Periods</th>
                        <th className="px-2 py-2.5">Start</th>
                        <th className="px-2 py-2.5">End</th>
                        <th className="px-2 py-2.5">Batch</th>
                        <th className="px-2 py-2.5">Type</th>
                        <th className="px-2 py-2.5">Subject</th>
                        <th className="px-2 py-2.5">Teacher</th>
                        <th className="px-2 py-2.5">Room / Lab</th>
                        <th className="px-2 py-2.5">Verification</th>
                        <th className="px-2 py-2.5 text-right">Del</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle bg-surface">
                      {entries.map((entry, idx) => {
                        const rowIssues = entry.row_issues || [];
                        const hasCriticalConflict = rowIssues.some(
                          (m) =>
                            !m.startsWith('MISSING_ROOM:') &&
                            !m.startsWith('MISSING_ACTIVITY_STAFF:') &&
                            !m.startsWith('STAFF_MAPPING_UNLINKED:') &&
                            !m.startsWith('NEEDS_MANUAL_REVIEW:')
                        );
                        const isUnreadable =
                          entry.confidence_status === 'uncertain' ||
                          rowIssues.some(
                            (m) =>
                              m.startsWith('MISSING_ROOM:') ||
                              m.startsWith('MISSING_SUBJECT:')
                          );
                        const needsReview = entry.needs_manual_review || isUnreadable;

                        const rowBg = hasCriticalConflict
                          ? 'bg-status-danger-bg/35'
                          : needsReview
                            ? 'bg-status-warning-bg/45'
                            : '';

                        const isUnconfirmedLabRoom =
                          !(entry.room || '').trim() && entry.room_confirmed === false;

                        return (
                          <React.Fragment key={idx}>
                            <tr className={rowBg}>
                              <td className="px-2 py-2 font-mono font-semibold text-ink-muted">
                                {idx + 1}
                              </td>

                              <td className="px-1.5 py-2">
                                <select
                                  aria-label={`Row ${idx + 1} Day`}
                                  value={entry.day_of_week}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, { day_of_week: e.target.value })
                                  }
                                  className="w-24 rounded-md border border-border-strong bg-surface px-1.5 py-1 text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                >
                                  <option value="">Day</option>
                                  {WEEKDAYS.map((day) => (
                                    <option key={day} value={day}>
                                      {day}
                                    </option>
                                  ))}
                                </select>
                              </td>

                              <td className="px-1.5 py-2">
                                <input
                                  aria-label={`Row ${idx + 1} Periods`}
                                  type="text"
                                  placeholder="1 or 2-4"
                                  value={
                                    entry.period_range ??
                                    (entry.period_number !== null
                                      ? String(entry.period_number)
                                      : '')
                                  }
                                  onChange={(e) => {
                                    const val = e.target.value;
                                    const firstNum = parseInt(val.split('-')[0], 10);
                                    onUpdateEntry(idx, {
                                      period_range: val || null,
                                      period_number: Number.isNaN(firstNum)
                                        ? null
                                        : firstNum,
                                    });
                                  }}
                                  className="w-14 rounded-md border border-border-strong bg-surface px-1.5 py-1 font-mono text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                />
                              </td>

                              <td className="px-1.5 py-2">
                                <input
                                  aria-label={`Row ${idx + 1} Start Time`}
                                  type="text"
                                  placeholder="09:00"
                                  value={entry.start_time}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, { start_time: e.target.value })
                                  }
                                  className="w-14 rounded-md border border-border-strong bg-surface px-1.5 py-1 font-mono text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                />
                              </td>

                              <td className="px-1.5 py-2">
                                <input
                                  aria-label={`Row ${idx + 1} End Time`}
                                  type="text"
                                  placeholder="09:50"
                                  value={entry.end_time}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, { end_time: e.target.value })
                                  }
                                  className="w-14 rounded-md border border-border-strong bg-surface px-1.5 py-1 font-mono text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                />
                              </td>

                              <td className="px-1.5 py-2">
                                <input
                                  aria-label={`Row ${idx + 1} Batch`}
                                  type="text"
                                  placeholder="Full"
                                  value={entry.batch ?? ''}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, {
                                      batch: e.target.value.trim().toUpperCase() || null,
                                    })
                                  }
                                  className="w-14 rounded-md border border-border-strong bg-surface px-1.5 py-1 font-mono text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                />
                              </td>

                              <td className="px-1.5 py-2">
                                <select
                                  aria-label={`Row ${idx + 1} Activity Type`}
                                  value={entry.activity_type || 'lecture'}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, {
                                      activity_type: e.target.value as ActivityType,
                                    })
                                  }
                                  className="w-22 rounded-md border border-border-strong bg-surface px-1.5 py-1 text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                >
                                  {ACTIVITY_TYPES.map((t) => (
                                    <option key={t.value} value={t.value}>
                                      {t.label}
                                    </option>
                                  ))}
                                </select>
                              </td>

                              <td className="px-1.5 py-2">
                                <input
                                  aria-label={`Row ${idx + 1} Subject`}
                                  type="text"
                                  placeholder="Subject name"
                                  value={entry.subject_name}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, { subject_name: e.target.value })
                                  }
                                  className="w-32 rounded-md border border-border-strong bg-surface px-2 py-1 text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                />
                              </td>

                              <td className="px-1.5 py-2">
                                <input
                                  aria-label={`Row ${idx + 1} Teacher`}
                                  type="text"
                                  list="assigned-teacher-suggestions"
                                  placeholder="Staff / Activity"
                                  value={entry.teacher_name}
                                  onChange={(e) =>
                                    onUpdateEntry(idx, {
                                      teacher_name: e.target.value,
                                      teacher_id: null,
                                    })
                                  }
                                  className="w-36 rounded-md border border-border-strong bg-surface px-2 py-1 text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                />
                              </td>

                              <td className="px-1.5 py-2">
                                <div className="flex items-center gap-1">
                                  <input
                                    aria-label={`Row ${idx + 1} Room`}
                                    type="text"
                                    placeholder={
                                      entry.activity_type === 'lab' ? 'Lab room?' : 'Room'
                                    }
                                    value={entry.room ?? ''}
                                    onChange={(e) =>
                                      onUpdateEntry(idx, {
                                        room: e.target.value,
                                        room_confirmed: e.target.value.trim().length > 0,
                                      })
                                    }
                                    className="w-20 rounded-md border border-border-strong bg-surface px-1.5 py-1 text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                                  />
                                  {isUnconfirmedLabRoom && (
                                    <button
                                      type="button"
                                      title="Confirm room is not required / TBD"
                                      onClick={() =>
                                        onUpdateEntry(idx, {
                                          room_confirmed: true,
                                          needs_manual_review: false,
                                          confidence_status: 'manual',
                                          review_reason: null,
                                        })
                                      }
                                      className="rounded border border-status-warning/40 bg-status-warning-bg px-1.5 py-1 text-[10px] font-semibold text-status-warning hover:bg-status-warning/20 whitespace-nowrap"
                                    >
                                      Confirm TBD
                                    </button>
                                  )}
                                </div>
                              </td>

                              <td className="px-2 py-2 whitespace-nowrap">
                                {hasCriticalConflict ? (
                                  <span className="inline-flex items-center gap-1 rounded-pill border border-status-danger/35 bg-status-danger-bg px-2 py-0.5 text-[11px] font-semibold text-status-danger">
                                    <AlertOctagon className="h-3 w-3" />
                                    Actual conflict
                                  </span>
                                ) : needsReview ? (
                                  <button
                                    type="button"
                                    title="Click to confirm this slot against the original timetable"
                                    onClick={() =>
                                      onUpdateEntry(idx, {
                                        needs_manual_review: false,
                                        confidence_status: 'manual',
                                        room_confirmed: true,
                                        review_reason: null,
                                      })
                                    }
                                    className="inline-flex items-center gap-1 rounded-pill border border-status-warning/40 bg-status-warning-bg px-2 py-0.5 text-[11px] font-semibold text-status-warning hover:bg-status-warning/20"
                                  >
                                    <AlertTriangle className="h-3 w-3" />
                                    {isUnreadable
                                      ? 'Unreadable / Confirm'
                                      : 'Manual review'}
                                  </button>
                                ) : (
                                  <span className="inline-flex items-center gap-1 rounded-pill border border-status-success/30 bg-status-success-bg px-2 py-0.5 text-[11px] font-semibold text-status-success">
                                    <CheckCircle2 className="h-3 w-3" />
                                    Verified
                                  </span>
                                )}
                              </td>

                              <td className="px-2 py-2 text-right">
                                <button
                                  type="button"
                                  aria-label={`Delete row ${idx + 1}`}
                                  onClick={() => onRemoveEntry(idx)}
                                  className="rounded-md p-1 text-ink-muted hover:bg-status-danger-bg hover:text-status-danger"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              </td>
                            </tr>

                            {(needsReview || rowIssues.length > 0) && (
                              <tr className={rowBg}>
                                <td colSpan={12} className="px-3 pb-2.5 pt-0 text-[11px]">
                                  {entry.review_reason && (
                                    <p className="font-medium text-status-warning">
                                      Review note: {entry.review_reason}
                                    </p>
                                  )}
                                  {rowIssues.map((msg, mIdx) => {
                                    const isInfoOnly =
                                      msg.startsWith('MISSING_ROOM:') ||
                                      msg.startsWith('MISSING_ACTIVITY_STAFF:') ||
                                      msg.startsWith('STAFF_MAPPING_UNLINKED:') ||
                                      msg.startsWith('NEEDS_MANUAL_REVIEW:');
                                    return (
                                      <p
                                        key={mIdx}
                                        className={
                                          isInfoOnly
                                            ? 'text-status-warning'
                                            : 'text-status-danger font-medium'
                                        }
                                      >
                                        • {msg}
                                      </p>
                                    );
                                  })}
                                </td>
                              </tr>
                            )}
                          </React.Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}

          {activeTab === 'batches' && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                {[
                  { key: 'ALL_VIEW', label: 'All Batches Combined' },
                  { key: 'FULL', label: 'Full Class Only' },
                  ...detectedBatches.map((b) => ({
                    key: b,
                    label: `Batch ${b} (Full + ${b} Labs)`,
                  })),
                ].map((opt) => (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setSelectedBatchFilter(opt.key)}
                    className={`rounded-pill border px-3 py-1 text-xs font-semibold transition-colors ${
                      selectedBatchFilter === opt.key
                        ? 'border-brand-gold bg-brand-soft text-brand-gold-hover'
                        : 'border-border-subtle bg-surface-elevated text-ink-secondary hover:text-ink-primary'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              <div className="space-y-3">
                {WEEKDAYS.map((day) => {
                  const dayRows = entries.filter((e) => {
                    if (e.day_of_week !== day) return false;
                    const eb = (e.batch || '').trim().toUpperCase();
                    if (selectedBatchFilter === 'ALL_VIEW') return true;
                    if (selectedBatchFilter === 'FULL') return !eb || eb === 'ALL';
                    return !eb || eb === 'ALL' || eb === selectedBatchFilter;
                  });
                  if (dayRows.length === 0) return null;

                  return (
                    <div
                      key={day}
                      className="rounded-control border border-border-subtle bg-surface-elevated/45 p-3 space-y-2"
                    >
                      <h5 className="font-display text-sm font-bold text-ink-primary">
                        {day} ({dayRows.length} slot{dayRows.length === 1 ? '' : 's'})
                      </h5>
                      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                        {dayRows
                          .slice()
                          .sort((a, b) => a.start_time.localeCompare(b.start_time))
                          .map((slot, sIdx) => (
                            <div
                              key={`${day}-${slot.start_time}-${slot.batch || 'all'}-${sIdx}`}
                              className={`rounded-control border p-2.5 text-xs ${
                                slot.batch
                                  ? 'border-brand-gold/35 bg-brand-soft/35'
                                  : 'border-border-subtle bg-surface'
                              }`}
                            >
                              <div className="flex items-center justify-between gap-1.5">
                                <span className="font-mono text-[11px] font-semibold text-ink-secondary">
                                  {slot.start_time}–{slot.end_time}
                                  {slot.period_range ? ` (P${slot.period_range})` : ''}
                                </span>
                                <StatusBadge tone={slot.batch ? 'gold' : 'neutral'}>
                                  {slot.batch ? `Batch ${slot.batch}` : 'Full Class'}
                                </StatusBadge>
                              </div>
                              <p className="mt-1 font-semibold text-ink-primary">
                                {slot.subject_name || 'Untitled Subject'}
                                {slot.subject_code ? ` (${slot.subject_code})` : ''}
                              </p>
                              <p className="text-[11px] text-ink-secondary">
                                Staff: {slot.teacher_name || 'Unassigned / Activity'}
                              </p>
                              <p className="text-[11px] text-ink-muted">
                                Room:{' '}
                                {slot.room
                                  ? slot.room
                                  : slot.room_confirmed
                                    ? 'Confirmed TBD / External'
                                    : 'Pending confirmation'}
                              </p>
                            </div>
                          ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {activeTab === 'mappings' && (
            <div className="space-y-3">
              {subjectStaffMappings.length === 0 ? (
                <div className="rounded-control border border-dashed border-border-strong bg-surface-elevated/40 px-5 py-8 text-center text-xs text-ink-secondary">
                  No separate Subject–Staff legend table was extracted from this file.
                  Teachers are matched directly from timetable cells.
                </div>
              ) : (
                <div className="overflow-x-auto rounded-control border border-border-subtle">
                  <table className="min-w-full divide-y divide-border-subtle text-xs">
                    <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                      <tr>
                        <th className="px-3 py-2.5">Code</th>
                        <th className="px-3 py-2.5">Subject</th>
                        <th className="px-3 py-2.5">Extracted Staff Name</th>
                        <th className="px-3 py-2.5">Faculty Directory Link</th>
                        <th className="px-3 py-2.5 text-right">Status / Confirm</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle bg-surface">
                      {subjectStaffMappings.map((item, mIdx) => {
                        const isMatchedAssigned =
                          item.match_status === 'matched_assigned';
                        const isConfirmedOrOk = isMatchedAssigned || item.confirmed;

                        return (
                          <tr
                            key={`${item.subject_code || item.subject_name}-${mIdx}`}
                            className={!isConfirmedOrOk ? 'bg-status-warning-bg/35' : ''}
                          >
                            <td className="px-3 py-2 font-mono font-semibold text-ink-secondary">
                              {item.subject_code || '—'}
                            </td>
                            <td className="px-3 py-2 font-semibold text-ink-primary">
                              {item.subject_name}
                            </td>
                            <td className="px-3 py-2 text-ink-secondary">
                              {item.staff_name || '—'}
                            </td>
                            <td className="px-3 py-2">
                              <select
                                aria-label={`Map faculty for ${item.subject_name}`}
                                value={item.matched_teacher_id ?? ''}
                                onChange={(e) => {
                                  const selectedId = e.target.value
                                    ? Number(e.target.value)
                                    : null;
                                  const picked = departmentTeachers.find(
                                    (t) => t.id === selectedId
                                  );
                                  onUpdateMapping(mIdx, {
                                    matched_teacher_id: selectedId,
                                    matched_teacher_name: picked?.full_name ?? null,
                                    confirmed: selectedId !== null || item.confirmed,
                                  });
                                }}
                                className="w-48 rounded-md border border-border-strong bg-surface px-2 py-1 text-xs text-ink-primary focus:border-brand-gold focus:outline-none"
                              >
                                <option value="">Keep external / unlinked name</option>
                                {departmentTeachers.map((t) => (
                                  <option key={t.id} value={t.id}>
                                    {t.full_name} ({t.teacher_code})
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td className="px-3 py-2 text-right whitespace-nowrap">
                              {isMatchedAssigned ? (
                                <StatusBadge tone="success">
                                  Matched &amp; Assigned
                                </StatusBadge>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() =>
                                    onUpdateMapping(mIdx, {
                                      confirmed: !item.confirmed,
                                    })
                                  }
                                  className={`inline-flex items-center gap-1 rounded-pill border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                                    item.confirmed
                                      ? 'border-status-success/35 bg-status-success-bg text-status-success'
                                      : 'border-status-warning/40 bg-status-warning-bg text-status-warning hover:bg-status-warning/20'
                                  }`}
                                >
                                  {item.confirmed ? (
                                    <>
                                      <CheckCircle2 className="h-3 w-3" />
                                      Confirmed
                                    </>
                                  ) : (
                                    <>
                                      <AlertTriangle className="h-3 w-3" />
                                      Confirm Mapping
                                    </>
                                  )}
                                </button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {suggestedTeachers.length > 0 && (
            <p className="flex items-center gap-1.5 text-[11px] text-ink-muted">
              <Check className="h-3.5 w-3.5 text-status-success" />
              Assigned teachers in database for this section:{' '}
              {suggestedTeachers.map((t) => t.full_name).join(', ')}
            </p>
          )}
        </div>
      </div>
    </section>
  );
};
