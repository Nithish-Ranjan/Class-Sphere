import React from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  FileWarning,
  Info,
  ShieldAlert,
} from 'lucide-react';
import { StatusBadge } from '@/components/common/StatusBadge';
import { VerificationReport, VerificationStatus } from '@/types';

interface VerificationReportPanelProps {
  report: VerificationReport;
  isDirty?: boolean;
}

const STATUS_CONFIG: Record<
  VerificationStatus,
  {
    label: string;
    tone: 'success' | 'warning' | 'danger';
    containerClass: string;
    icon: React.ReactNode;
  }
> = {
  verified: {
    label: 'Verified',
    tone: 'success',
    containerClass: 'border-status-success/30 bg-status-success-bg/50',
    icon: <CheckCircle2 className="h-5 w-5 text-status-success" />,
  },
  needs_correction: {
    label: 'Needs correction',
    tone: 'warning',
    containerClass: 'border-status-warning/35 bg-status-warning-bg/60',
    icon: <AlertTriangle className="h-5 w-5 text-status-warning" />,
  },
  blocked: {
    label: 'Blocked',
    tone: 'danger',
    containerClass: 'border-status-danger/35 bg-status-danger-bg/60',
    icon: <AlertOctagon className="h-5 w-5 text-status-danger" />,
  },
};

export const VerificationReportPanel: React.FC<VerificationReportPanelProps> = ({
  report,
  isDirty = false,
}) => {
  const cfg = STATUS_CONFIG[report.verification_status];

  return (
    <section
      aria-label="Timetable verification report"
      className="card-surface p-6 space-y-5"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="font-display text-xl font-bold text-ink-primary">
            Verification Report
          </h3>
          <p className="text-xs text-ink-secondary">
            Deterministic conflict &amp; database assignment audit checked at{' '}
            {new Date(report.checked_at).toLocaleTimeString()}
          </p>
        </div>

        <StatusBadge tone={isDirty ? 'warning' : cfg.tone} className="px-3.5 py-1 text-xs">
          {isDirty ? 'Pending Re-Verification' : cfg.label}
        </StatusBadge>
      </div>

      {/* Status Summary Banner */}
      <div className={`flex items-start gap-3 rounded-control border p-4 ${cfg.containerClass}`}>
        <div className="mt-0.5 shrink-0">{cfg.icon}</div>
        <div className="space-y-1">
          <p className="text-sm font-semibold text-ink-primary">{report.summary}</p>
          {isDirty && (
            <p className="text-xs font-medium text-status-warning">
              You edited entries in the table below. Click &ldquo;Re-Verify Schedule&rdquo; to
              re-run validation before approving and publishing.
            </p>
          )}
        </div>
      </div>

      {/* 6 Report Counters */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-control border border-border-subtle bg-surface-elevated/55 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Total Detected
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-ink-primary">
            {report.total_entries}
          </p>
        </div>

        <div className="rounded-control border border-status-success/30 bg-status-success-bg/40 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-status-success">
            Verified Slots
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-status-success">
            {report.successfully_extracted_entries}
          </p>
        </div>

        <div className="rounded-control border border-status-warning/30 bg-status-warning-bg/45 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-status-warning">
            Manual Review Required
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-status-warning">
            {report.entries_requiring_review}
          </p>
        </div>

        <div className="rounded-control border border-status-danger/30 bg-status-danger-bg/45 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-status-danger">
            Actual Conflicts
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-status-danger">
            {report.critical_conflicts.length}
          </p>
        </div>

        <div className="rounded-control border border-border-subtle bg-surface-elevated/55 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Warnings
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-ink-primary">
            {report.warnings.length}
          </p>
        </div>

        <div className="rounded-control border border-border-subtle bg-surface-elevated/55 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Missing / Unreadable
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-ink-primary">
            {report.missing_information.length}
          </p>
        </div>
      </div>

      {/* Detailed Findings Lists */}
      <div className="space-y-4">
        {report.critical_conflicts.length > 0 && (
          <div className="rounded-control border border-status-danger/30 bg-status-danger-bg/45 p-4 space-y-2">
            <h4 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-status-danger">
              <ShieldAlert className="h-4 w-4" />
              Actual Scheduling Conflicts ({report.critical_conflicts.length})
            </h4>
            <ul className="space-y-1.5 text-xs text-ink-primary">
              {report.critical_conflicts.map((issue, idx) => (
                <li key={`${issue.code}-${idx}`} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-status-danger" />
                  <div>
                    <span className="font-semibold text-status-danger">
                      [{issue.category}]
                    </span>{' '}
                    {issue.message}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}

        {report.missing_information.length > 0 && (
          <div className="rounded-control border border-status-warning/35 bg-status-warning-bg/50 p-4 space-y-2">
            <h4 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-status-warning">
              <FileWarning className="h-4 w-4" />
              Manual Review Required / Unreadable Information (
              {report.missing_information.length})
            </h4>
            <ul className="space-y-1.5 text-xs text-ink-primary">
              {report.missing_information.map((issue, idx) => (
                <li key={`${issue.code}-${idx}`} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-status-warning" />
                  <div>
                    <span className="font-semibold text-status-warning">
                      [{issue.category}]
                    </span>{' '}
                    {issue.message}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}

        {report.warnings.length > 0 && (
          <div className="rounded-control border border-status-info/30 bg-status-info-bg/50 p-4 space-y-2">
            <h4 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-status-info">
              <Info className="h-4 w-4" />
              Advisory Warnings ({report.warnings.length})
            </h4>
            <ul className="space-y-1.5 text-xs text-ink-primary">
              {report.warnings.map((issue, idx) => (
                <li key={`${issue.code}-${idx}`} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-status-info" />
                  <div>
                    <span className="font-semibold text-status-info">
                      [{issue.category}]
                    </span>{' '}
                    {issue.message}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
};
