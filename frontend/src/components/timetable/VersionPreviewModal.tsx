import React, { useEffect, useState } from 'react';
import { CheckCircle2, Download, FileText, X } from 'lucide-react';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { timetableService } from '@/services/timetableService';
import { TimetableVersion } from '@/types';

interface VersionPreviewModalProps {
  version: TimetableVersion | null;
  contextTitle: string;
  onClose: () => void;
}

export const VersionPreviewModal: React.FC<VersionPreviewModalProps> = ({
  version,
  contextTitle,
  onClose,
}) => {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!version) {
      setBlobUrl(null);
      return;
    }

    let active = true;
    let createdUrl: string | null = null;

    setIsLoading(true);
    setError(null);
    timetableService
      .fetchVersionFileBlobUrl(version.id)
      .then((url) => {
        createdUrl = url;
        if (active) {
          setBlobUrl(url);
        } else {
          URL.revokeObjectURL(url);
        }
      })
      .catch((err) => {
        if (active) {
          setError(
            extractApiErrorMessage(err, 'Unable to load timetable file preview.')
          );
        }
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [version]);

  if (!version) return null;

  const isPdf = version.mime_type === 'application/pdf';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink-primary/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="preview-modal-title"
    >
      <div className="card-elevated flex max-h-[92vh] w-full max-w-6xl flex-col overflow-hidden bg-surface">
        <div className="flex items-start justify-between gap-4 border-b border-border-subtle px-6 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3
                id="preview-modal-title"
                className="font-display text-lg font-bold text-ink-primary"
              >
                {contextTitle} — Version {version.version_number}
              </h3>
              <StatusBadge tone={version.is_latest ? 'success' : 'neutral'}>
                {version.is_latest ? 'Latest Version' : 'Archived Version'}
              </StatusBadge>
              <StatusBadge tone="success">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {version.verification_status === 'verified'
                  ? 'Verified & Approved'
                  : version.verification_status}
              </StatusBadge>
            </div>
            <p className="mt-0.5 text-xs text-ink-secondary">
              {version.file_name} • Published{' '}
              {new Date(version.published_at).toLocaleString()} by{' '}
              {version.published_by_name} • {version.recipient_count} recipient(s)
            </p>
          </div>

          <div className="flex items-center gap-2">
            {blobUrl && (
              <a
                href={blobUrl}
                download={version.file_name}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" />
                Download
              </a>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close preview"
              className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-elevated hover:text-ink-primary"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-auto bg-surface-elevated/40 p-4 sm:p-6 space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-5 space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Original Uploaded File
              </h4>
              {isLoading && <LoadingState label="Loading timetable file..." />}
              {error && <ErrorBanner message={error} />}
              {!isLoading && !error && blobUrl && (
                <div className="overflow-hidden rounded-control border border-border-subtle bg-surface">
                  {isPdf ? (
                    <iframe
                      title={`Timetable ${version.file_name}`}
                      src={blobUrl}
                      className="h-[55vh] w-full"
                    />
                  ) : (
                    <img
                      src={blobUrl}
                      alt={`Timetable ${version.file_name}`}
                      className="mx-auto max-h-[58vh] w-auto object-contain p-3"
                    />
                  )}
                </div>
              )}
              {!isLoading && !error && !blobUrl && (
                <div className="flex flex-col items-center py-12 text-ink-muted">
                  <FileText className="h-8 w-8" />
                  <p className="mt-2 text-sm">No preview available.</p>
                </div>
              )}
            </div>

            <div className="lg:col-span-7 space-y-3">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Saved Verified Schedule ({version.entries.length} Slot
                {version.entries.length === 1 ? '' : 's'})
              </h4>

              {version.verification_report && (
                <div className="rounded-control border border-status-success/30 bg-status-success-bg/50 px-3.5 py-2.5 text-xs text-ink-primary">
                  {version.verification_report.summary}
                </div>
              )}

              {version.entries.length === 0 ? (
                <p className="rounded-control border border-border-subtle bg-surface px-4 py-6 text-xs text-ink-muted">
                  No structured entries recorded for this version.
                </p>
              ) : (
                <div className="overflow-x-auto rounded-control border border-border-subtle bg-surface">
                  <table className="min-w-full divide-y divide-border-subtle text-xs">
                    <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                      <tr>
                        <th className="px-3 py-2">Day</th>
                        <th className="px-3 py-2">Per.</th>
                        <th className="px-3 py-2">Time</th>
                        <th className="px-3 py-2">Subject</th>
                        <th className="px-3 py-2">Batch</th>
                        <th className="px-3 py-2">Teacher</th>
                        <th className="px-3 py-2">Room</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {version.entries.map((entry, idx) => (
                        <tr key={entry.id ?? idx}>
                          <td className="px-3 py-2 font-semibold text-ink-primary whitespace-nowrap">
                            {entry.day_of_week}
                          </td>
                          <td className="px-3 py-2 font-mono text-ink-secondary whitespace-nowrap">
                            {entry.period_range || entry.period_number || '—'}
                          </td>
                          <td className="px-3 py-2 font-mono text-ink-secondary whitespace-nowrap">
                            {entry.start_time}–{entry.end_time}
                          </td>
                          <td className="px-3 py-2 font-medium text-ink-primary">
                            {entry.subject_name}
                            {entry.subject_code ? (
                              <span className="ml-1 font-mono text-[11px] text-ink-muted">
                                ({entry.subject_code})
                              </span>
                            ) : null}
                          </td>
                          <td className="px-3 py-2 font-mono text-ink-secondary whitespace-nowrap">
                            {entry.batch ? (
                              <StatusBadge tone="gold">{entry.batch}</StatusBadge>
                            ) : (
                              'All'
                            )}
                          </td>
                          <td className="px-3 py-2 text-ink-secondary">
                            {entry.teacher_name}
                          </td>
                          <td className="px-3 py-2 text-ink-muted whitespace-nowrap">
                            {entry.room || (entry.activity_type === 'lab' ? 'Lab TBD' : '—')}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
