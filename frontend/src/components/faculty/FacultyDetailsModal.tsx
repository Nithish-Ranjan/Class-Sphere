import React from 'react';
import {
  BookOpen,
  Building2,
  Calendar,
  Mail,
  Pencil,
  Phone,
  ShieldAlert,
  UserCheck,
  X,
} from 'lucide-react';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Teacher } from '@/types';

interface FacultyDetailsModalProps {
  teacher: Teacher | null;
  onClose: () => void;
  onEdit: (teacher: Teacher) => void;
  onManageAssignments: (teacher: Teacher) => void;
  onToggleStatus: (teacher: Teacher) => void;
  isUpdatingStatus?: boolean;
}

export const FacultyDetailsModal: React.FC<FacultyDetailsModalProps> = ({
  teacher,
  onClose,
  onEdit,
  onManageAssignments,
  onToggleStatus,
  isUpdatingStatus = false,
}) => {
  if (!teacher) return null;

  const attendanceCount = teacher.attendance_sessions_count ?? 0;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink-primary/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="faculty-details-modal-title"
    >
      <div className="card-elevated flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden bg-surface">
        <div className="flex items-start justify-between gap-4 border-b border-border-subtle px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
              <UserCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2
                  id="faculty-details-modal-title"
                  className="font-display text-xl font-bold text-ink-primary"
                >
                  {teacher.full_name}
                </h2>
                <span className="rounded-md bg-surface-elevated px-2 py-0.5 font-mono text-xs font-medium text-ink-secondary border border-border-subtle">
                  {teacher.teacher_code}
                </span>
              </div>
              <p className="text-xs text-brand-gold-hover font-medium">
                {teacher.designation} • {teacher.department_name} ({teacher.department_code})
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="btn-ghost min-h-[36px] px-2 py-1"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          <div className="flex flex-wrap gap-2">
            <StatusBadge tone={teacher.is_active ? 'success' : 'danger'}>
              {teacher.is_active ? 'Active Account' : 'Deactivated'}
            </StatusBadge>
            <StatusBadge tone={teacher.has_portal_account ? 'gold' : 'neutral'}>
              {teacher.has_portal_account ? 'Faculty Portal Enabled' : 'Portal Not Provisioned'}
            </StatusBadge>
            <StatusBadge tone="neutral">
              {attendanceCount} Attendance Session(s)
            </StatusBadge>
          </div>

          <div className="grid gap-3 rounded-control border border-border-subtle bg-surface-elevated/50 p-4 sm:grid-cols-2 text-xs">
            <div className="flex items-center gap-2 text-ink-secondary">
              <Mail className="h-4 w-4 text-ink-muted shrink-0" />
              <div>
                <p className="text-[11px] uppercase tracking-wider text-ink-muted">Email</p>
                <p className="font-medium text-ink-primary">{teacher.email}</p>
              </div>
            </div>

            <div className="flex items-center gap-2 text-ink-secondary">
              <Phone className="h-4 w-4 text-ink-muted shrink-0" />
              <div>
                <p className="text-[11px] uppercase tracking-wider text-ink-muted">Phone Number</p>
                <p className="font-medium text-ink-primary">
                  {teacher.phone_number || 'Not provided'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 text-ink-secondary">
              <Building2 className="h-4 w-4 text-ink-muted shrink-0" />
              <div>
                <p className="text-[11px] uppercase tracking-wider text-ink-muted">Specialization</p>
                <p className="font-medium text-ink-primary">
                  {teacher.specialization || 'Not specified'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 text-ink-secondary">
              <Calendar className="h-4 w-4 text-ink-muted shrink-0" />
              <div>
                <p className="text-[11px] uppercase tracking-wider text-ink-muted">Added On</p>
                <p className="font-medium text-ink-primary">
                  {teacher.created_at
                    ? new Date(teacher.created_at).toLocaleDateString()
                    : 'Seeded record'}
                </p>
              </div>
            </div>
          </div>

          {attendanceCount > 0 && (
            <div className="flex items-start gap-2.5 rounded-control border border-brand-gold/30 bg-brand-soft/35 px-4 py-3 text-xs text-ink-secondary">
              <ShieldAlert className="h-4 w-4 text-brand-gold-hover shrink-0 mt-0.5" />
              <span>
                This faculty member has <strong>{attendanceCount}</strong> historical attendance
                session(s). Permanent deletion is disabled to preserve audit records; use{' '}
                <strong>Deactivate</strong> if login access should be suspended.
              </span>
            </div>
          )}

          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                <BookOpen className="h-4 w-4" />
                Assigned Subjects &amp; Classes ({teacher.assignments.length})
              </h3>
              <button
                type="button"
                onClick={() => onManageAssignments(teacher)}
                className="btn-secondary min-h-[32px] px-3 py-1 text-xs"
              >
                Update Assignments
              </button>
            </div>

            {teacher.assignments.length === 0 ? (
              <p className="rounded-control border border-dashed border-border-strong p-3 text-xs italic text-ink-muted">
                No active class/section assignments recorded yet.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-control border border-border-subtle">
                <table className="min-w-full divide-y divide-border-subtle text-xs">
                  <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                    <tr>
                      <th className="px-3 py-2">Class &amp; Section</th>
                      <th className="px-3 py-2">Subject</th>
                      <th className="px-3 py-2">Academic Year</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle bg-surface">
                    {teacher.assignments.map((a) => (
                      <tr key={a.id}>
                        <td className="px-3 py-2 font-semibold text-ink-primary">
                          Class {a.class_code} -{' '}
                          {a.section_name.startsWith('Section') ? a.section_name : `Section ${a.section_name}`}
                        </td>
                        <td className="px-3 py-2 text-ink-secondary">
                          {a.subject_name}
                          {a.subject_code ? ` (${a.subject_code})` : ''}
                        </td>
                        <td className="px-3 py-2 text-ink-muted">
                          {a.academic_year_label.replace(/-/g, '–')}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle px-6 py-4">
          <button
            type="button"
            disabled={isUpdatingStatus}
            onClick={() => onToggleStatus(teacher)}
            className={
              teacher.is_active
                ? 'btn-secondary text-xs text-status-danger border-status-danger/30 hover:bg-status-danger-bg'
                : 'btn-secondary text-xs text-status-success border-status-success/30 hover:bg-status-success-bg'
            }
          >
            {teacher.is_active ? 'Deactivate Account' : 'Activate Account'}
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onEdit(teacher)}
              className="btn-secondary text-xs"
            >
              <Pencil className="h-3.5 w-3.5" />
              Edit Details
            </button>
            <button type="button" onClick={onClose} className="btn-primary text-xs">
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
