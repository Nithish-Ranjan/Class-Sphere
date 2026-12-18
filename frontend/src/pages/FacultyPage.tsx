import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BookOpen,
  Check,
  Copy,
  Eye,
  Mail,
  Pencil,
  Phone,
  Plus,
  Power,
  Search,
  Users,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { FacultyAssignmentsModal } from '@/components/faculty/FacultyAssignmentsModal';
import { FacultyDetailsModal } from '@/components/faculty/FacultyDetailsModal';
import { FacultyFormModal } from '@/components/faculty/FacultyFormModal';
import { academicService } from '@/services/academicService';
import { extractApiErrorMessage } from '@/services/api';
import { facultyService } from '@/services/facultyService';
import { AcademicStructure, Teacher } from '@/types';

export const FacultyPage: React.FC = () => {
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [structure, setStructure] = useState<AcademicStructure | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedClassId, setSelectedClassId] = useState<string>('');
  const [selectedSectionId, setSelectedSectionId] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Legacy inline portal login provisioning (for seeded profiles without user_id)
  const [provisioningTeacher, setProvisioningTeacher] = useState<Teacher | null>(null);
  const [portalPassword, setPortalPassword] = useState('');
  const [provisionStatus, setProvisionStatus] = useState<string | null>(null);
  const [provisionError, setProvisionError] = useState<string | null>(null);
  const [isProvisioning, setIsProvisioning] = useState(false);

  // HOD Faculty Management Modals & Action State
  const [formModalState, setFormModalState] = useState<{
    isOpen: boolean;
    mode: 'create' | 'edit';
    teacher: Teacher | null;
  }>({ isOpen: false, mode: 'create', teacher: null });
  const [assignmentsTeacher, setAssignmentsTeacher] = useState<Teacher | null>(null);
  const [detailsTeacher, setDetailsTeacher] = useState<Teacher | null>(null);
  const [statusUpdatingId, setStatusUpdatingId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [createdCredentials, setCreatedCredentials] = useState<{
    fullName: string;
    email: string;
    password: string;
  } | null>(null);
  const [copiedCredentials, setCopiedCredentials] = useState(false);

  const handleEnableLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!provisioningTeacher || portalPassword.length < 8) return;
    setIsProvisioning(true);
    setProvisionError(null);
    setProvisionStatus(null);
    try {
      const res = await facultyService.enableLogin(provisioningTeacher.id, portalPassword);
      setTeachers((prev) =>
        prev.map((t) =>
          t.id === provisioningTeacher.id ? { ...t, has_portal_account: true } : t
        )
      );
      setProvisionStatus(res.message);
      setProvisioningTeacher(null);
      setPortalPassword('');
    } catch (err) {
      setProvisionError(extractApiErrorMessage(err, 'Failed to enable faculty login.'));
    } finally {
      setIsProvisioning(false);
    }
  };

  const loadInitialData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [facultyRes, academicRes] = await Promise.all([
        facultyService.list({ include_inactive: true }),
        academicService.getStructure(),
      ]);
      setTeachers(facultyRes.items);
      setStructure(academicRes);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load faculty directory.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadInitialData();
  }, [loadInitialData]);

  const upsertTeacherInState = (updated: Teacher) => {
    setTeachers((prev) => {
      const exists = prev.some((item) => item.id === updated.id);
      const next = exists
        ? prev.map((item) => (item.id === updated.id ? updated : item))
        : [updated, ...prev];
      return next.sort((a, b) => {
        if (a.is_active !== b.is_active) return a.is_active ? -1 : 1;
        return a.full_name.localeCompare(b.full_name);
      });
    });
    if (detailsTeacher?.id === updated.id) {
      setDetailsTeacher(updated);
    }
  };

  const handleToggleStatus = async (teacher: Teacher) => {
    setActionError(null);
    setProvisionStatus(null);
    setStatusUpdatingId(teacher.id);
    try {
      const updated = await facultyService.updateStatus(teacher.id, !teacher.is_active);
      upsertTeacherInState(updated);
      setProvisionStatus(
        `${updated.full_name} (${updated.teacher_code}) has been ${
          updated.is_active ? 'activated' : 'deactivated'
        }.`
      );
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Failed to update faculty account status.'));
    } finally {
      setStatusUpdatingId(null);
    }
  };

  const handleCopyCredentials = async () => {
    if (!createdCredentials) return;
    try {
      await navigator.clipboard.writeText(
        `Faculty Portal Login\nName: ${createdCredentials.fullName}\nEmail: ${createdCredentials.email}\nTemporary Password: ${createdCredentials.password}`
      );
      setCopiedCredentials(true);
      window.setTimeout(() => setCopiedCredentials(false), 2000);
    } catch {
      // Clipboard API may be unavailable in restricted contexts
    }
  };

  const availableSections = useMemo(() => {
    if (!structure) return [];
    if (!selectedClassId) return structure.sections;
    const classIdNum = Number(selectedClassId);
    return structure.sections.filter((sec) => sec.class_id === classIdNum);
  }, [structure, selectedClassId]);

  const filteredTeachers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const clsId = selectedClassId ? Number(selectedClassId) : null;
    const secId = selectedSectionId ? Number(selectedSectionId) : null;

    return teachers.filter((teacher) => {
      if (statusFilter === 'active' && !teacher.is_active) return false;
      if (statusFilter === 'inactive' && teacher.is_active) return false;

      const matchesSearch =
        !q ||
        teacher.full_name.toLowerCase().includes(q) ||
        teacher.teacher_code.toLowerCase().includes(q) ||
        teacher.email.toLowerCase().includes(q) ||
        (teacher.phone_number || '').toLowerCase().includes(q) ||
        teacher.designation.toLowerCase().includes(q) ||
        (teacher.specialization || '').toLowerCase().includes(q) ||
        teacher.assignments.some((a) => a.subject_name.toLowerCase().includes(q));

      if (!matchesSearch) return false;

      if (clsId || secId) {
        return teacher.assignments.some((a) => {
          if (clsId && a.class_id !== clsId) return false;
          if (secId && a.section_id !== secId) return false;
          return true;
        });
      }

      return true;
    });
  }, [teachers, searchQuery, selectedClassId, selectedSectionId, statusFilter]);

  if (isLoading) {
    return <LoadingState label="Loading faculty records from PostgreSQL..." />;
  }

  if (error) {
    return <ErrorBanner message={error} onRetry={loadInitialData} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Department Faculty
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            Verified faculty roster, portal accounts, and active class/section teaching
            assignments.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge tone="gold">
            <Users className="h-3.5 w-3.5" />
            {filteredTeachers.length} of {teachers.length} Faculty Shown
          </StatusBadge>
          <button
            type="button"
            onClick={() => {
              setActionError(null);
              setCreatedCredentials(null);
              setFormModalState({ isOpen: true, mode: 'create', teacher: null });
            }}
            className="btn-primary"
          >
            <Plus className="h-4 w-4" />
            Add Faculty
          </button>
        </div>
      </div>

      {provisionStatus && (
        <div className="rounded-control border border-status-success/30 bg-status-success-bg px-4 py-3 text-xs font-medium text-status-success">
          {provisionStatus}
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="rounded-control border border-status-danger/30 bg-status-danger-bg px-4 py-3 text-xs font-medium text-status-danger"
        >
          {actionError}
        </div>
      )}

      {createdCredentials && (
        <div className="rounded-control border border-brand-gold/35 bg-brand-soft/45 px-4 py-3 text-xs flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5 text-ink-primary">
            <p className="font-semibold">
              Faculty Portal account ready for {createdCredentials.fullName}
            </p>
            <p className="text-ink-secondary">
              Email: <span className="font-mono font-semibold">{createdCredentials.email}</span> •
              Password:{' '}
              <span className="font-mono font-semibold">{createdCredentials.password}</span>
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void handleCopyCredentials()}
              className="btn-secondary min-h-[32px] px-3 py-1 text-xs"
            >
              {copiedCredentials ? (
                <>
                  <Check className="h-3.5 w-3.5 text-status-success" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" />
                  Copy Credentials
                </>
              )}
            </button>
            <button
              type="button"
              onClick={() => setCreatedCredentials(null)}
              className="btn-ghost min-h-[32px] px-2.5 py-1 text-xs"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {/* Filter & Search Bar */}
      <div className="card-surface p-4 sm:p-5">
        <div className="grid gap-4 md:grid-cols-12">
          <div className="md:col-span-5">
            <label htmlFor="faculty-search" className="label-text">
              Search Faculty
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
              <input
                id="faculty-search"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search by name, ID, email, phone, or subject..."
                className="input-control pl-10"
              />
            </div>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="faculty-class-filter" className="label-text">
              Filter by Class
            </label>
            <select
              id="faculty-class-filter"
              value={selectedClassId}
              onChange={(e) => {
                setSelectedClassId(e.target.value);
                setSelectedSectionId('');
              }}
              className="select-control"
            >
              <option value="">All Classes</option>
              {structure?.classes.map((cls) => (
                <option key={cls.id} value={cls.id}>
                  {cls.name}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="faculty-section-filter" className="label-text">
              Section
            </label>
            <select
              id="faculty-section-filter"
              value={selectedSectionId}
              onChange={(e) => setSelectedSectionId(e.target.value)}
              className="select-control"
            >
              <option value="">All Sections</option>
              {availableSections.map((sec) => (
                <option key={sec.id} value={sec.id}>
                  {sec.name}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="faculty-status-filter" className="label-text">
              Account Status
            </label>
            <select
              id="faculty-status-filter"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as 'all' | 'active' | 'inactive')
              }
              className="select-control"
            >
              <option value="all">All</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
        </div>
      </div>

      {/* Faculty List */}
      {filteredTeachers.length === 0 ? (
        <EmptyState
          icon={<Users className="h-6 w-6" />}
          title="No matching faculty records"
          description={
            teachers.length === 0
              ? 'No faculty members have been registered for this department yet.'
              : 'No teachers match your current search or class/section filter.'
          }
          action={
            teachers.length > 0 ? (
              <button
                type="button"
                onClick={() => {
                  setSearchQuery('');
                  setSelectedClassId('');
                  setSelectedSectionId('');
                  setStatusFilter('all');
                }}
                className="btn-secondary text-xs"
              >
                Reset Filters
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {filteredTeachers.map((teacher) => (
            <article
              key={teacher.id}
              className={`card-surface p-5 sm:p-6 flex flex-col justify-between gap-4 ${
                teacher.is_active ? '' : 'opacity-75'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-sans text-lg font-bold text-ink-primary">
                      {teacher.full_name}
                    </h2>
                    <span className="rounded-md bg-surface-elevated px-2 py-0.5 font-mono text-xs font-medium text-ink-secondary border border-border-subtle">
                      {teacher.teacher_code}
                    </span>
                  </div>
                  <p className="mt-0.5 text-sm font-medium text-brand-gold-hover">
                    {teacher.designation} • {teacher.department_name}
                  </p>
                  {teacher.specialization && (
                    <p className="mt-1 text-xs text-ink-secondary">{teacher.specialization}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={teacher.is_active ? 'success' : 'danger'}>
                    {teacher.is_active ? 'Active' : 'Inactive'}
                  </StatusBadge>
                  {teacher.has_portal_account ? (
                    <StatusBadge tone="gold">Portal Enabled</StatusBadge>
                  ) : teacher.is_active ? (
                    <button
                      type="button"
                      onClick={() => {
                        setProvisioningTeacher(teacher);
                        setPortalPassword('');
                        setProvisionError(null);
                      }}
                      className="btn-secondary min-h-[30px] px-2.5 py-1 text-xs"
                    >
                      Enable Portal Login
                    </button>
                  ) : null}
                </div>
              </div>

              {provisioningTeacher?.id === teacher.id && (
                <form
                  onSubmit={handleEnableLogin}
                  className="rounded-control border border-brand-gold/30 bg-brand-soft/40 p-3 space-y-2"
                >
                  <p className="text-xs font-semibold text-ink-primary">
                    Set initial Faculty Portal password for {teacher.email}
                  </p>
                  {provisionError && (
                    <p className="text-xs text-status-danger">{provisionError}</p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="password"
                      minLength={8}
                      required
                      placeholder="Min 8 chars"
                      value={portalPassword}
                      onChange={(e) => setPortalPassword(e.target.value)}
                      className="input-control py-1.5 text-xs flex-1"
                    />
                    <button
                      type="submit"
                      disabled={isProvisioning || portalPassword.length < 8}
                      className="btn-primary py-1.5 px-3 text-xs"
                    >
                      {isProvisioning ? 'Saving...' : 'Create Login'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setProvisioningTeacher(null)}
                      className="btn-ghost py-1.5 px-2.5 text-xs"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              )}

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-secondary">
                <span className="inline-flex items-center gap-1.5">
                  <Mail className="h-3.5 w-3.5 text-ink-muted" />
                  <span>{teacher.email}</span>
                </span>
                {teacher.phone_number && (
                  <span className="inline-flex items-center gap-1.5">
                    <Phone className="h-3.5 w-3.5 text-ink-muted" />
                    <span>{teacher.phone_number}</span>
                  </span>
                )}
              </div>

              <div className="border-t border-border-subtle pt-3">
                <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  <BookOpen className="h-3.5 w-3.5" />
                  Class &amp; Section Assignments ({teacher.assignments.length})
                </p>

                {teacher.assignments.length === 0 ? (
                  <p className="text-xs italic text-ink-muted">
                    No active class/section assignments recorded.
                  </p>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {teacher.assignments.map((assignment) => (
                      <div
                        key={assignment.id}
                        className="rounded-lg border border-border-subtle bg-surface-elevated/80 px-2.5 py-1.5 text-xs"
                      >
                        <span className="font-semibold text-ink-primary">
                          {assignment.class_code} ({assignment.section_name})
                        </span>
                        <span className="text-ink-muted"> • {assignment.subject_name}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Management Action Bar */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-3">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setDetailsTeacher(teacher)}
                    className="btn-secondary min-h-[32px] px-2.5 py-1 text-xs"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    View
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setActionError(null);
                      setFormModalState({ isOpen: true, mode: 'edit', teacher });
                    }}
                    className="btn-secondary min-h-[32px] px-2.5 py-1 text-xs"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setActionError(null);
                      setAssignmentsTeacher(teacher);
                    }}
                    className="btn-secondary min-h-[32px] px-2.5 py-1 text-xs"
                  >
                    <BookOpen className="h-3.5 w-3.5" />
                    Assign Classes
                  </button>
                </div>

                <button
                  type="button"
                  disabled={statusUpdatingId === teacher.id}
                  onClick={() => void handleToggleStatus(teacher)}
                  className={
                    teacher.is_active
                      ? 'btn-ghost min-h-[32px] px-2.5 py-1 text-xs text-status-danger hover:bg-status-danger-bg'
                      : 'btn-ghost min-h-[32px] px-2.5 py-1 text-xs text-status-success hover:bg-status-success-bg'
                  }
                >
                  <Power className="h-3.5 w-3.5" />
                  {statusUpdatingId === teacher.id
                    ? 'Updating...'
                    : teacher.is_active
                    ? 'Deactivate'
                    : 'Activate'}
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Add / Edit Faculty Modal */}
      <FacultyFormModal
        isOpen={formModalState.isOpen}
        mode={formModalState.mode}
        teacher={formModalState.teacher}
        structure={structure}
        onClose={() =>
          setFormModalState({ isOpen: false, mode: 'create', teacher: null })
        }
        onSaved={(saved, credentials) => {
          upsertTeacherInState(saved);
          setFormModalState({ isOpen: false, mode: 'create', teacher: null });
          if (credentials) {
            setCreatedCredentials({
              fullName: saved.full_name,
              email: credentials.email,
              password: credentials.password,
            });
            setProvisionStatus(
              `Added faculty member ${saved.full_name} (${saved.teacher_code}) with Faculty Portal login enabled.`
            );
          } else {
            setProvisionStatus(
              `Updated faculty details for ${saved.full_name} (${saved.teacher_code}).`
            );
          }
        }}
      />

      {/* Manage Class & Subject Assignments Modal */}
      <FacultyAssignmentsModal
        teacher={assignmentsTeacher}
        structure={structure}
        onClose={() => setAssignmentsTeacher(null)}
        onSaved={(updated) => {
          upsertTeacherInState(updated);
          setAssignmentsTeacher(null);
          setProvisionStatus(
            `Updated class and subject assignments for ${updated.full_name} (${updated.assignments.length} active).`
          );
        }}
      />

      {/* View Faculty Details Modal */}
      <FacultyDetailsModal
        teacher={detailsTeacher}
        onClose={() => setDetailsTeacher(null)}
        onEdit={(teacher) => {
          setDetailsTeacher(null);
          setFormModalState({ isOpen: true, mode: 'edit', teacher });
        }}
        onManageAssignments={(teacher) => {
          setDetailsTeacher(null);
          setAssignmentsTeacher(teacher);
        }}
        onToggleStatus={(teacher) => void handleToggleStatus(teacher)}
        isUpdatingStatus={statusUpdatingId === detailsTeacher?.id}
      />
    </div>
  );
};
