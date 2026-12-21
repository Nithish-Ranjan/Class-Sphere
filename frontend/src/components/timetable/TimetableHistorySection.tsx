import React, { useState } from 'react';
import {
  CalendarClock,
  ChevronDown,
  ChevronUp,
  Clock,
  Eye,
  FileText,
  History,
  Users,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { VersionPreviewModal } from '@/components/timetable/VersionPreviewModal';
import { TimetableSummary, TimetableVersion } from '@/types';

interface TimetableHistorySectionProps {
  timetables: TimetableSummary[];
}

export const TimetableHistorySection: React.FC<TimetableHistorySectionProps> = ({
  timetables,
}) => {
  const [expandedIds, setExpandedIds] = useState<Record<number, boolean>>({});
  const [previewState, setPreviewState] = useState<{
    version: TimetableVersion;
    title: string;
  } | null>(null);

  const toggleExpanded = (timetableId: number) => {
    setExpandedIds((prev) => ({
      ...prev,
      [timetableId]: !prev[timetableId],
    }));
  };

  if (timetables.length === 0) {
    return (
      <EmptyState
        icon={<History className="h-6 w-6" />}
        title="No published timetables yet"
        description="Once you upload and publish a timetable above, it will appear here with full version history and recipient records."
      />
    );
  }

  return (
    <section aria-label="Publication history and versions" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-2xl font-bold text-ink-primary">
            Publication History &amp; Versions
          </h2>
          <p className="text-sm text-ink-secondary">
            Every revision is preserved in PostgreSQL with timestamps, status, and
            notified faculty counts.
          </p>
        </div>
        <StatusBadge tone="gold">
          <CalendarClock className="h-3.5 w-3.5" />
          {timetables.length} Active Schedule(s)
        </StatusBadge>
      </div>

      <div className="space-y-4">
        {timetables.map((tt) => {
          const isExpanded = Boolean(expandedIds[tt.id]);
          const contextTitle = `${tt.class_name} (${tt.section_name})`;
          const latestVersion = tt.versions[0];

          return (
            <article key={tt.id} className="card-surface overflow-hidden">
              <div className="p-5 sm:p-6">
                <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-display text-lg font-bold text-ink-primary">
                        Class {tt.class_name.replace(/^Class\s+/i, '')} -{' '}
                        {tt.section_name.startsWith('Section') ? tt.section_name : `Section ${tt.section_name}`}
                      </h3>
                      <StatusBadge tone="success">
                        {tt.status.toUpperCase()} • v{tt.latest_version_number} (Latest)
                      </StatusBadge>
                      <StatusBadge tone="gold">
                        {tt.latest_verification_status.toUpperCase()}
                      </StatusBadge>
                    </div>
                    <p className="text-xs text-ink-secondary">
                      {tt.department_name} ({tt.department_code}) • AY{' '}
                      {tt.academic_year_label.replace(/-/g, '–')}
                    </p>
                    <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-ink-muted">
                      <span className="inline-flex items-center gap-1.5">
                        <FileText className="h-3.5 w-3.5" />
                        {tt.latest_file_name}
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <Users className="h-3.5 w-3.5" />
                        {tt.latest_recipient_count} Teacher Recipient(s)
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <Clock className="h-3.5 w-3.5" />
                        {new Date(tt.latest_published_at).toLocaleString()}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5">
                    {latestVersion && (
                      <button
                        type="button"
                        onClick={() =>
                          setPreviewState({
                            version: latestVersion,
                            title: contextTitle,
                          })
                        }
                        className="btn-secondary px-3.5 py-2 text-xs"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Preview Latest
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => toggleExpanded(tt.id)}
                      className="btn-ghost border border-border-subtle px-3.5 py-2 text-xs"
                    >
                      <History className="h-3.5 w-3.5" />
                      <span>
                        {tt.versions.length} Version{tt.versions.length === 1 ? '' : 's'}
                      </span>
                      {isExpanded ? (
                        <ChevronUp className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                </div>

                {isExpanded && (
                  <div className="mt-5 border-t border-border-subtle pt-4">
                    <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                      Version Timeline
                    </h4>
                    <div className="space-y-2.5">
                      {tt.versions.map((ver) => (
                        <div
                          key={ver.id}
                          className={`flex flex-col gap-3 rounded-control border p-3.5 sm:flex-row sm:items-center sm:justify-between ${
                            ver.is_latest
                              ? 'border-brand-gold/40 bg-brand-soft/35'
                              : 'border-border-subtle bg-surface-elevated/50'
                          }`}
                        >
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-xs font-bold text-ink-primary">
                                v{ver.version_number}
                              </span>
                              <StatusBadge tone={ver.is_latest ? 'gold' : 'neutral'}>
                                {ver.is_latest ? 'Latest' : 'Preserved Previous'}
                              </StatusBadge>
                              <StatusBadge tone="success">
                                {ver.publication_status}
                              </StatusBadge>
                              <span className="text-xs font-medium text-ink-primary">
                                {ver.file_name}
                              </span>
                            </div>
                            <p className="text-xs text-ink-secondary">
                              Published {new Date(ver.published_at).toLocaleString()} by{' '}
                              {ver.published_by_name} • {ver.recipient_count} recipient(s)
                              {ver.notes ? ` • Note: ${ver.notes}` : ''}
                            </p>
                          </div>

                          <button
                            type="button"
                            onClick={() =>
                              setPreviewState({
                                version: ver,
                                title: contextTitle,
                              })
                            }
                            className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Preview v{ver.version_number}
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </article>
          );
        })}
      </div>

      <VersionPreviewModal
        version={previewState?.version || null}
        contextTitle={previewState?.title || ''}
        onClose={() => setPreviewState(null)}
      />
    </section>
  );
};
