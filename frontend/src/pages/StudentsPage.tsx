import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowRightLeft,
  CheckCircle2,
  ChevronDown,
  Eye,
  GraduationCap,
  Loader2,
  Power,
  Search,
  ShieldAlert,
  Trash2,
  UserMinus,
  UserPlus,
  X,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { academicService } from '@/services/academicService';
import { extractApiErrorMessage } from '@/services/api';
import { studentService } from '@/services/studentService';
import { AcademicStructure, StudentProfile } from '@/types';

export const StudentsPage: React.FC = () => {
  const [structure, setStructure] = useState<AcademicStructure | null>(null);
  const [students, setStudents] = useState<StudentProfile[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [filterClassId, setFilterClassId] = useState('');
  const [filterSectionId, setFilterSectionId] = useState('');
  const [filterStatus, setFilterStatus] = useState<'all' | 'active' | 'unassigned' | 'inactive'>('all');

  // Lifecycle management modals & feedback
  const [actionBanner, setActionBanner] = useState<{
    tone: 'success' | 'error';
    text: string;
  } | null>(null);
  const [detailStudent, setDetailStudent] = useState<StudentProfile | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [reassignStudent, setReassignStudent] = useState<StudentProfile | null>(null);
  const [reassignYearId, setReassignYearId] = useState('');
  const [reassignClassId, setReassignClassId] = useState('');
  const [reassignSectionId, setReassignSectionId] = useState('');
  const [reassignBatch, setReassignBatch] = useState('');
  const [reviewingReassign, setReviewingReassign] = useState(false);
  const [reassignSubmitting, setReassignSubmitting] = useState(false);

  const [openMenuStudentId, setOpenMenuStudentId] = useState<number | null>(null);
  const [confirmRemoveStudent, setConfirmRemoveStudent] = useState<StudentProfile | null>(null);
  const [confirmStatusTarget, setConfirmStatusTarget] = useState<{
    student: StudentProfile;
    nextActive: boolean;
  } | null>(null);
  const [deleteTargetStudent, setDeleteTargetStudent] = useState<StudentProfile | null>(null);
  const [deleteAcknowledge, setDeleteAcknowledge] = useState(false);
  const [deleteConfirmCode, setDeleteConfirmCode] = useState('');
  const [lifecycleBusy, setLifecycleBusy] = useState(false);

  // Create student form state
  const [studentCode, setStudentCode] = useState('');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [academicYearId, setAcademicYearId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [classId, setClassId] = useState('');
  const [sectionId, setSectionId] = useState('');
  const [batch, setBatch] = useState('');
  const [manualOnly, setManualOnly] = useState(false);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const [academicRes, studentRes] = await Promise.all([
        academicService.getStructure(),
        studentService.list(),
      ]);
      setStructure(academicRes);
      setStudents(studentRes.items);

      const defaultYear =
        academicRes.academic_years.find((y) => y.is_current) ||
        academicRes.academic_years[0];
      const defaultDept = academicRes.departments[0];
      if (defaultYear) setAcademicYearId(String(defaultYear.id));
      if (defaultDept) {
        setDepartmentId(String(defaultDept.id));
        const deptClasses = academicRes.classes.filter(
          (c) => c.department_id === defaultDept.id
        );
        if (deptClasses[0]) {
          setClassId(String(deptClasses[0].id));
          if (deptClasses[0].sections[0]) {
            setSectionId(String(deptClasses[0].sections[0].id));
          }
        }
      }
    } catch (err) {
      setLoadError(extractApiErrorMessage(err, 'Failed to load student directory.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (openMenuStudentId === null) return;
    const handleDocClick = () => setOpenMenuStudentId(null);
    window.addEventListener('click', handleDocClick);
    return () => window.removeEventListener('click', handleDocClick);
  }, [openMenuStudentId]);

  const availableClasses = useMemo(() => {
    if (!structure || !departmentId) return [];
    return structure.classes.filter((c) => String(c.department_id) === departmentId);
  }, [structure, departmentId]);

  const availableSections = useMemo(() => {
    if (!classId) return [];
    return availableClasses.find((c) => String(c.id) === classId)?.sections || [];
  }, [availableClasses, classId]);

  const filteredSectionsForList = useMemo(() => {
    if (!structure || !filterClassId) return structure?.sections || [];
    return structure.sections.filter((s) => String(s.class_id) === filterClassId);
  }, [structure, filterClassId]);

  const filteredStudents = useMemo(() => {
    const q = search.trim().toLowerCase();
    return students.filter((s) => {
      if (filterClassId && String(s.class_id ?? '') !== filterClassId) return false;
      if (filterSectionId && String(s.section_id ?? '') !== filterSectionId) return false;
      if (filterStatus === 'active' && (!s.is_active || s.class_id === null)) return false;
      if (filterStatus === 'unassigned' && s.class_id !== null) return false;
      if (filterStatus === 'inactive' && s.is_active) return false;
      if (!q) return true;
      return (
        s.full_name.toLowerCase().includes(q) ||
        s.student_code.toLowerCase().includes(q) ||
        s.email.toLowerCase().includes(q)
      );
    });
  }, [students, filterClassId, filterSectionId, filterStatus, search]);

  const reassignSections = useMemo(() => {
    if (!structure || !reassignClassId) return [];
    return structure.classes.find((c) => String(c.id) === reassignClassId)?.sections || [];
  }, [structure, reassignClassId]);

  const replaceStudentInState = (updated: StudentProfile) => {
    setStudents((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    if (detailStudent?.id === updated.id) {
      setDetailStudent(updated);
    }
  };

  const openDetailModal = async (stu: StudentProfile) => {
    setDetailStudent(stu);
    setDetailLoading(true);
    try {
      const fresh = await studentService.getDetail(stu.id);
      replaceStudentInState(fresh);
    } catch {
      // Keep existing snapshot if detail refresh fails
    } finally {
      setDetailLoading(false);
    }
  };

  const openReassignModal = (stu: StudentProfile) => {
    const targetYear =
      stu.academic_year_id ||
      structure?.academic_years.find((y) => y.is_current)?.id ||
      structure?.academic_years[0]?.id;
    const deptClasses =
      structure?.classes.filter((c) => c.department_id === stu.department_id) || [];
    const targetClass =
      deptClasses.find((c) => c.id === stu.class_id) || deptClasses[0] || structure?.classes[0];
    const targetSection =
      targetClass?.sections.find((sec) => sec.id === stu.section_id) || targetClass?.sections[0];

    setReassignYearId(targetYear ? String(targetYear) : '');
    setReassignClassId(targetClass ? String(targetClass.id) : '');
    setReassignSectionId(targetSection ? String(targetSection.id) : '');
    setReassignBatch(stu.batch || '');
    setReviewingReassign(false);
    setReassignStudent(stu);
  };

  const openPermanentDeleteModal = (stu: StudentProfile) => {
    setDeleteAcknowledge(false);
    setDeleteConfirmCode('');
    setDeleteTargetStudent(stu);
  };

  const refreshStudentsOnly = async () => {
    const res = await studentService.list();
    setStudents(res.items);
  };

  const handleConfirmRemoveEnrollment = async () => {
    if (!confirmRemoveStudent) return;
    setLifecycleBusy(true);
    setActionBanner(null);
    try {
      const res = await studentService.removeEnrollment(confirmRemoveStudent.id);
      replaceStudentInState(res.student);
      setActionBanner({ tone: 'success', text: res.message });
      setConfirmRemoveStudent(null);
    } catch (err) {
      setActionBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to remove student from class/section.'),
      });
    } finally {
      setLifecycleBusy(false);
    }
  };

  const handleConfirmStatusChange = async () => {
    if (!confirmStatusTarget) return;
    setLifecycleBusy(true);
    setActionBanner(null);
    try {
      const res = await studentService.updateStatus(
        confirmStatusTarget.student.id,
        confirmStatusTarget.nextActive
      );
      replaceStudentInState(res.student);
      setActionBanner({ tone: 'success', text: res.message });
      setConfirmStatusTarget(null);
    } catch (err) {
      setActionBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to update student account status.'),
      });
    } finally {
      setLifecycleBusy(false);
    }
  };

  const handleReassignSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reassignStudent || !reassignClassId || !reassignSectionId) return;
    if (!reviewingReassign) {
      setReviewingReassign(true);
      return;
    }
    setReassignSubmitting(true);
    setActionBanner(null);
    try {
      const res = await studentService.reassign(reassignStudent.id, {
        academic_year_id: reassignYearId ? Number(reassignYearId) : undefined,
        class_id: Number(reassignClassId),
        section_id: Number(reassignSectionId),
        batch: reassignBatch.trim() ? reassignBatch.trim() : null,
      });
      replaceStudentInState(res.student);
      setActionBanner({ tone: 'success', text: res.message });
      setReassignStudent(null);
      setReviewingReassign(false);
      await refreshStudentsOnly();
    } catch (err) {
      setActionBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to reassign student class/section.'),
      });
    } finally {
      setReassignSubmitting(false);
    }
  };

  const handleConfirmPermanentDelete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!deleteTargetStudent) return;
    if (
      !deleteAcknowledge ||
      deleteConfirmCode.trim().toUpperCase() !== deleteTargetStudent.student_code.toUpperCase()
    ) {
      return;
    }
    setLifecycleBusy(true);
    setActionBanner(null);
    try {
      const res = await studentService.permanentlyDelete(deleteTargetStudent.id);
      if (detailStudent?.id === deleteTargetStudent.id) {
        setDetailStudent(null);
      }
      setDeleteTargetStudent(null);
      setDeleteAcknowledge(false);
      setDeleteConfirmCode('');
      await refreshStudentsOnly();
      setActionBanner({ tone: 'success', text: res.message });
    } catch (err) {
      setActionBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to permanently delete student record.'),
      });
    } finally {
      setLifecycleBusy(false);
    }
  };

  const handleCreateStudent = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setSubmitSuccess(null);
    if (
      !studentCode.trim() ||
      !fullName.trim() ||
      !email.trim() ||
      password.length < 8 ||
      !academicYearId ||
      !departmentId ||
      !classId ||
      !sectionId
    ) {
      setSubmitError(
        'Please complete all required student fields (password must be at least 8 characters).'
      );
      return;
    }

    setIsSubmitting(true);
    try {
      const created = await studentService.create({
        student_code: studentCode.trim(),
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        academic_year_id: Number(academicYearId),
        department_id: Number(departmentId),
        class_id: Number(classId),
        section_id: Number(sectionId),
        batch: batch.trim() || null,
        manual_attendance_only: manualOnly,
      });
      setStudents((prev) => [...prev, created]);
      setStudentCode('');
      setFullName('');
      setEmail('');
      setPassword('');
      setBatch('');
      setManualOnly(false);
      setSubmitSuccess(
        `Registered ${created.full_name} (${created.student_code}) in ${created.class_name} — ${created.section_name}.`
      );
    } catch (err) {
      setSubmitError(extractApiErrorMessage(err, 'Unable to register student account.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return <LoadingState label="Loading student directory and academic structure..." />;
  }

  if (loadError) {
    return <ErrorBanner message={loadError} onRetry={() => void loadData()} />;
  }

  return (
    <div className="space-y-8">
      <section className="flex flex-col gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
          Student Enrollment Governance
        </span>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
          Student Registration &amp; Face Enrollment Status
        </h1>
        <p className="text-sm text-ink-secondary">
          Create department student accounts linked to existing classes and sections. Enrolled
          students complete consent and reference face verification in their Student Portal.
        </p>
      </section>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Student Registration Form */}
        <section className="card-surface p-6 space-y-4 lg:col-span-5">
          <div className="flex items-center gap-2 border-b border-border-subtle pb-3">
            <UserPlus className="h-5 w-5 text-brand-gold-hover" />
            <h2 className="font-display text-lg font-bold text-ink-primary">
              Register Student Account
            </h2>
          </div>

          {submitError && (
            <div
              role="alert"
              className="rounded-control border border-status-danger/30 bg-status-danger-bg px-3.5 py-2.5 text-xs font-medium text-status-danger"
            >
              {submitError}
            </div>
          )}

          {submitSuccess && (
            <div className="flex items-start gap-2 rounded-control border border-status-success/30 bg-status-success-bg px-3.5 py-2.5 text-xs font-medium text-status-success">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{submitSuccess}</span>
            </div>
          )}

          <form onSubmit={handleCreateStudent} className="space-y-3.5">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="stu-code" className="label-text">
                  Student ID / USN *
                </label>
                <input
                  id="stu-code"
                  type="text"
                  required
                  placeholder="STU-CSE-001"
                  value={studentCode}
                  onChange={(e) => setStudentCode(e.target.value)}
                  className="input-control"
                />
              </div>

              <div>
                <label htmlFor="stu-batch" className="label-text">
                  Lab Batch (Optional)
                </label>
                <input
                  id="stu-batch"
                  type="text"
                  placeholder="B1, B2, or B3"
                  value={batch}
                  onChange={(e) => setBatch(e.target.value)}
                  className="input-control"
                />
              </div>
            </div>

            <div>
              <label htmlFor="stu-name" className="label-text">
                Full Name *
              </label>
              <input
                id="stu-name"
                type="text"
                required
                placeholder="Student full name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-control"
              />
            </div>

            <div>
              <label htmlFor="stu-email" className="label-text">
                Student Email *
              </label>
              <input
                id="stu-email"
                type="email"
                required
                placeholder="student@classsphere.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-control"
              />
            </div>

            <div>
              <label htmlFor="stu-pass" className="label-text">
                Initial Password (min 8 chars) *
              </label>
              <input
                id="stu-pass"
                type="password"
                required
                minLength={8}
                placeholder="Temporary password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input-control"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="stu-year" className="label-text">
                  Academic Year *
                </label>
                <select
                  id="stu-year"
                  value={academicYearId}
                  onChange={(e) => setAcademicYearId(e.target.value)}
                  className="select-control"
                >
                  {structure?.academic_years.map((y) => (
                    <option key={y.id} value={y.id}>
                      {y.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="stu-dept" className="label-text">
                  Department *
                </label>
                <select
                  id="stu-dept"
                  value={departmentId}
                  onChange={(e) => {
                    setDepartmentId(e.target.value);
                    setClassId('');
                    setSectionId('');
                  }}
                  className="select-control"
                >
                  {structure?.departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="stu-class" className="label-text">
                  Class *
                </label>
                <select
                  id="stu-class"
                  value={classId}
                  onChange={(e) => {
                    const cid = e.target.value;
                    setClassId(cid);
                    const nextSecs =
                      availableClasses.find((c) => String(c.id) === cid)?.sections || [];
                    setSectionId(nextSecs[0] ? String(nextSecs[0].id) : '');
                  }}
                  className="select-control"
                >
                  <option value="">Select class</option>
                  {availableClasses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="stu-sec" className="label-text">
                  Section *
                </label>
                <select
                  id="stu-sec"
                  value={sectionId}
                  onChange={(e) => setSectionId(e.target.value)}
                  className="select-control"
                >
                  <option value="">Select section</option>
                  {availableSections.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <label className="flex items-start gap-2.5 rounded-control border border-border-subtle bg-surface-elevated/45 p-3 text-xs text-ink-secondary cursor-pointer">
              <input
                type="checkbox"
                checked={manualOnly}
                onChange={(e) => setManualOnly(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-brand-gold"
              />
              <span>
                Use <strong>manual attendance alternative</strong> (student opts out of
                biometric enrollment)
              </span>
            </label>

            <button
              type="submit"
              disabled={isSubmitting}
              className="btn-primary w-full py-2.5 text-sm font-semibold"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Creating Account...
                </>
              ) : (
                'Register Student'
              )}
            </button>
          </form>
        </section>

        {/* Right: Student Roster */}
        <section className="card-surface p-6 space-y-4 lg:col-span-7">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <GraduationCap className="h-5 w-5 text-brand-gold-hover" />
                <h2 className="font-display text-lg font-bold text-ink-primary">
                  Registered Students ({filteredStudents.length})
                </h2>
              </div>
              <span className="text-[11px] font-medium text-ink-muted">
                Attendance records &amp; face templates are always retained
              </span>
            </div>

            {actionBanner && (
              <div
                role={actionBanner.tone === 'error' ? 'alert' : 'status'}
                className={`flex items-start justify-between gap-2 rounded-control border px-3.5 py-2.5 text-xs font-medium ${
                  actionBanner.tone === 'success'
                    ? 'border-status-success/30 bg-status-success-bg text-status-success'
                    : 'border-status-danger/30 bg-status-danger-bg text-status-danger'
                }`}
              >
                <span>{actionBanner.text}</span>
                <button
                  type="button"
                  onClick={() => setActionBanner(null)}
                  className="text-current opacity-70 hover:opacity-100"
                  aria-label="Dismiss notification"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted" />
                <input
                  type="text"
                  aria-label="Search students by ID, name, or email"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search ID, name, email..."
                  className="input-control pl-8 py-2 text-xs"
                />
              </div>

              <select
                aria-label="Filter students by class"
                value={filterClassId}
                onChange={(e) => {
                  setFilterClassId(e.target.value);
                  setFilterSectionId('');
                }}
                className="select-control py-2 text-xs"
              >
                <option value="">All Classes</option>
                {structure?.classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter students by section"
                value={filterSectionId}
                onChange={(e) => setFilterSectionId(e.target.value)}
                className="select-control py-2 text-xs"
              >
                <option value="">All Sections</option>
                {filteredSectionsForList.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter students by status"
                value={filterStatus}
                onChange={(e) =>
                  setFilterStatus(
                    e.target.value as 'all' | 'active' | 'unassigned' | 'inactive'
                  )
                }
                className="select-control py-2 text-xs"
              >
                <option value="all">All Statuses</option>
                <option value="active">Active &amp; Enrolled</option>
                <option value="unassigned">Unassigned Class</option>
                <option value="inactive">Deactivated</option>
              </select>
            </div>
          </div>

          {filteredStudents.length === 0 ? (
            <EmptyState
              icon={<GraduationCap className="h-6 w-6" />}
              title="No matching students found"
              description="Adjust your filters or use the registration form to add student accounts linked to a class and section."
            />
          ) : (
            <>
              {/* Mobile Student Cards */}
              <div className="space-y-2.5 md:hidden">
                {filteredStudents.map((stu) => (
                  <article
                    key={stu.id}
                    className={`rounded-control border p-3.5 text-xs space-y-2.5 ${
                      stu.is_active
                        ? 'border-border-subtle bg-surface-elevated/40'
                        : 'border-border-subtle bg-surface-muted/40 opacity-85'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-ink-primary">{stu.full_name}</p>
                        <p className="font-mono text-[11px] text-ink-muted">
                          {stu.student_code}
                          {stu.batch ? ` • Batch ${stu.batch}` : ''}
                        </p>
                      </div>
                      <span className="text-[11px] font-medium text-ink-secondary">
                        {stu.class_code && stu.section_name
                          ? `${stu.class_code} • ${stu.section_name}`
                          : 'Unassigned Class'}
                      </span>
                    </div>
                    <p className="text-[11px] text-ink-muted break-all">{stu.email}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {!stu.is_active ? (
                        <StatusBadge tone="danger">Deactivated</StatusBadge>
                      ) : stu.class_id === null ? (
                        <StatusBadge tone="warning">Unassigned Class</StatusBadge>
                      ) : (
                        <StatusBadge tone="success">Active</StatusBadge>
                      )}
                      {stu.biometric_consent ? (
                        <StatusBadge tone="info">Consented</StatusBadge>
                      ) : stu.manual_attendance_only ? (
                        <StatusBadge tone="info">Manual Alternative</StatusBadge>
                      ) : (
                        <StatusBadge tone="neutral">Consent Pending</StatusBadge>
                      )}
                      {stu.face_enrollment_status === 'enrolled' ? (
                        <StatusBadge tone="success">Face Enrolled</StatusBadge>
                      ) : stu.face_enrollment_status === 'withdrawn' ? (
                        <StatusBadge tone="warning">Withdrawn</StatusBadge>
                      ) : stu.face_enrollment_status === 'rejected' ? (
                        <StatusBadge tone="danger">
                          <ShieldAlert className="h-3 w-3" />
                          Retry Needed
                        </StatusBadge>
                      ) : (
                        <StatusBadge tone="neutral">Not Enrolled</StatusBadge>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-1.5 border-t border-border-subtle pt-2">
                      <button
                        type="button"
                        onClick={() => void openDetailModal(stu)}
                        className="btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        <Eye className="h-3 w-3" />
                        Details &amp; Actions
                      </button>
                      <button
                        type="button"
                        onClick={() => openReassignModal(stu)}
                        className="btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        <ArrowRightLeft className="h-3 w-3" />
                        Reassign
                      </button>
                      {stu.class_id !== null && (
                        <button
                          type="button"
                          onClick={() => setConfirmRemoveStudent(stu)}
                          className="btn-secondary px-2.5 py-1 text-[11px] text-status-warning hover:border-status-warning/40"
                        >
                          <UserMinus className="h-3 w-3" />
                          Remove Class
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          setConfirmStatusTarget({ student: stu, nextActive: !stu.is_active })
                        }
                        className={`btn-secondary px-2.5 py-1 text-[11px] ${
                          stu.is_active ? 'text-status-danger' : 'text-status-success'
                        }`}
                      >
                        <Power className="h-3 w-3" />
                        {stu.is_active ? 'Deactivate' : 'Reactivate'}
                      </button>
                      <button
                        type="button"
                        onClick={() => openPermanentDeleteModal(stu)}
                        className="btn-secondary px-2.5 py-1 text-[11px] text-status-danger border-status-danger/30 hover:bg-status-danger-bg"
                      >
                        <Trash2 className="h-3 w-3" />
                        Delete
                      </button>
                    </div>
                  </article>
                ))}
              </div>

              {/* Desktop Table */}
              <div className="hidden md:block overflow-x-auto lg:overflow-visible rounded-control border border-border-subtle">
                <table className="min-w-full divide-y divide-border-subtle text-xs">
                  <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                    <tr>
                      <th className="px-3 py-2.5">Student ID</th>
                      <th className="px-3 py-2.5">Name &amp; Email</th>
                      <th className="px-3 py-2.5">Class / Section</th>
                      <th className="px-3 py-2.5">Account &amp; Face</th>
                      <th className="px-3 py-2.5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle bg-surface">
                    {filteredStudents.map((stu) => (
                      <tr key={stu.id} className={!stu.is_active ? 'bg-surface-muted/30' : undefined}>
                        <td className="px-3 py-2.5 font-mono font-semibold text-ink-primary whitespace-nowrap">
                          {stu.student_code}
                          {stu.batch && (
                            <span className="ml-1.5 rounded bg-brand-soft px-1.5 py-0.5 text-[10px] text-brand-gold-hover">
                              {stu.batch}
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5">
                          <p className="font-semibold text-ink-primary">{stu.full_name}</p>
                          <p className="text-[11px] text-ink-muted">{stu.email}</p>
                        </td>
                        <td className="px-3 py-2.5 text-ink-secondary whitespace-nowrap">
                          {stu.class_code && stu.section_name ? (
                            <span>
                              {stu.class_code} • {stu.section_name}
                            </span>
                          ) : (
                            <StatusBadge tone="warning">Unassigned Class</StatusBadge>
                          )}
                        </td>
                        <td className="px-3 py-2.5 whitespace-nowrap">
                          <div className="flex flex-wrap gap-1">
                            {stu.is_active ? (
                              <StatusBadge tone="success">Active</StatusBadge>
                            ) : (
                              <StatusBadge tone="danger">Deactivated</StatusBadge>
                            )}
                            {stu.face_enrollment_status === 'enrolled' ? (
                              <StatusBadge tone="info">Face Enrolled</StatusBadge>
                            ) : stu.face_enrollment_status === 'withdrawn' ? (
                              <StatusBadge tone="warning">Withdrawn</StatusBadge>
                            ) : stu.face_enrollment_status === 'rejected' ? (
                              <StatusBadge tone="danger">Retry</StatusBadge>
                            ) : (
                              <StatusBadge tone="neutral">No Face</StatusBadge>
                            )}
                          </div>
                        </td>
                        <td className="px-3 py-2.5 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => void openDetailModal(stu)}
                              title="Open Student Details & Actions Panel"
                              className="rounded-control border border-border-subtle px-2 py-1 text-[11px] font-medium text-ink-secondary hover:bg-surface-elevated hover:text-ink-primary"
                            >
                              Details
                            </button>
                            <div className="relative inline-block text-left">
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setOpenMenuStudentId((prev) =>
                                    prev === stu.id ? null : stu.id
                                  );
                                }}
                                aria-expanded={openMenuStudentId === stu.id}
                                aria-haspopup="menu"
                                className="inline-flex items-center gap-1 rounded-control border border-border-strong bg-surface-elevated px-2.5 py-1 text-[11px] font-semibold text-ink-primary hover:bg-surface-muted"
                              >
                                Actions
                                <ChevronDown className="h-3 w-3" />
                              </button>
                              {openMenuStudentId === stu.id && (
                                <div
                                  role="menu"
                                  onClick={(e) => e.stopPropagation()}
                                  className="absolute right-0 z-30 mt-1 w-52 rounded-card border border-border-strong bg-surface p-1.5 text-left shadow-elevated"
                                >
                                  <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => {
                                      setOpenMenuStudentId(null);
                                      openReassignModal(stu);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-control px-2.5 py-1.5 text-xs font-medium text-ink-primary hover:bg-surface-elevated"
                                  >
                                    <ArrowRightLeft className="h-3.5 w-3.5 text-brand-gold-hover" />
                                    Reassign Student
                                  </button>
                                  {stu.class_id !== null && (
                                    <button
                                      type="button"
                                      role="menuitem"
                                      onClick={() => {
                                        setOpenMenuStudentId(null);
                                        setConfirmRemoveStudent(stu);
                                      }}
                                      className="flex w-full items-center gap-2 rounded-control px-2.5 py-1.5 text-xs font-medium text-status-warning hover:bg-status-warning-bg"
                                    >
                                      <UserMinus className="h-3.5 w-3.5" />
                                      Remove from Class
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => {
                                      setOpenMenuStudentId(null);
                                      setConfirmStatusTarget({
                                        student: stu,
                                        nextActive: !stu.is_active,
                                      });
                                    }}
                                    className={`flex w-full items-center gap-2 rounded-control px-2.5 py-1.5 text-xs font-medium ${
                                      stu.is_active
                                        ? 'text-status-warning hover:bg-status-warning-bg'
                                        : 'text-status-success hover:bg-status-success-bg'
                                    }`}
                                  >
                                    <Power className="h-3.5 w-3.5" />
                                    {stu.is_active ? 'Deactivate Account' : 'Reactivate Account'}
                                  </button>
                                  <div className="my-1 border-t border-border-subtle" />
                                  <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => {
                                      setOpenMenuStudentId(null);
                                      openPermanentDeleteModal(stu);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-control px-2.5 py-1.5 text-xs font-semibold text-status-danger hover:bg-status-danger-bg"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" />
                                    Permanently Delete Student
                                  </button>
                                </div>
                              )}
                            </div>
                          </div>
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

      {/* Modal 1: Student Details & Contextual Action Panel */}
      {detailStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="student-detail-title"
        >
          <div className="w-full max-w-lg rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4">
            <div className="flex items-start justify-between gap-3 border-b border-border-subtle pb-3">
              <div>
                <p className="font-mono text-xs font-semibold text-brand-gold-hover">
                  {detailStudent.student_code}
                </p>
                <h3
                  id="student-detail-title"
                  className="font-display text-lg font-bold text-ink-primary"
                >
                  {detailStudent.full_name}
                </h3>
                <p className="text-xs text-ink-muted">{detailStudent.email}</p>
              </div>
              <button
                type="button"
                onClick={() => setDetailStudent(null)}
                className="rounded-control p-1 text-ink-muted hover:bg-surface-elevated hover:text-ink-primary"
                aria-label="Close student details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {detailLoading ? (
              <div className="flex items-center gap-2 py-4 text-xs text-ink-secondary">
                <Loader2 className="h-4 w-4 animate-spin" />
                Refreshing student record...
              </div>
            ) : (
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Department &amp; Year
                  </dt>
                  <dd className="mt-1 font-medium text-ink-primary">
                    {detailStudent.department_code} • {detailStudent.academic_year_label}
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Class &amp; Section
                  </dt>
                  <dd className="mt-1 font-medium text-ink-primary">
                    {detailStudent.class_name && detailStudent.section_name
                      ? `${detailStudent.class_name} (${detailStudent.section_name})`
                      : 'Unassigned (Removed from Class)'}
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Portal Account Status
                  </dt>
                  <dd className="mt-1">
                    {detailStudent.is_active ? (
                      <StatusBadge tone="success">Active</StatusBadge>
                    ) : (
                      <StatusBadge tone="danger">Deactivated</StatusBadge>
                    )}
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Face Enrollment
                  </dt>
                  <dd className="mt-1 font-medium text-ink-primary capitalize">
                    {detailStudent.face_enrollment_status.replace('_', ' ')}
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Historical Attendance Records
                  </dt>
                  <dd className="mt-1 font-semibold text-ink-primary">
                    {detailStudent.attendance_records_count ?? 0} preserved record(s)
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Attendance Mode
                  </dt>
                  <dd className="mt-1 font-medium text-ink-primary">
                    {detailStudent.manual_attendance_only
                      ? 'Manual Alternative'
                      : detailStudent.biometric_consent
                        ? 'Biometric Consented'
                        : 'Pending Student Consent'}
                  </dd>
                </div>
              </dl>
            )}

            <div className="border-t border-border-subtle pt-3 space-y-2.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                Student Actions
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={() => {
                    const target = detailStudent;
                    setDetailStudent(null);
                    openReassignModal(target);
                  }}
                  className="btn-secondary justify-start text-xs"
                >
                  <ArrowRightLeft className="h-3.5 w-3.5 text-brand-gold-hover" />
                  Reassign Student
                </button>
                {detailStudent.class_id !== null && (
                  <button
                    type="button"
                    onClick={() => {
                      const target = detailStudent;
                      setDetailStudent(null);
                      setConfirmRemoveStudent(target);
                    }}
                    className="btn-secondary justify-start text-xs text-status-warning"
                  >
                    <UserMinus className="h-3.5 w-3.5" />
                    Remove from Class
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => {
                    const target = detailStudent;
                    setDetailStudent(null);
                    setConfirmStatusTarget({
                      student: target,
                      nextActive: !target.is_active,
                    });
                  }}
                  className={`btn-secondary justify-start text-xs ${
                    detailStudent.is_active ? 'text-status-warning' : 'text-status-success'
                  }`}
                >
                  <Power className="h-3.5 w-3.5" />
                  {detailStudent.is_active ? 'Deactivate Account' : 'Reactivate Account'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const target = detailStudent;
                    setDetailStudent(null);
                    openPermanentDeleteModal(target);
                  }}
                  className="btn-secondary justify-start text-xs text-status-danger border-status-danger/30 hover:bg-status-danger-bg"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Permanently Delete Student
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Modal 2: Reassign Student Section (with current display & confirmation step) */}
      {reassignStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="reassign-student-title"
        >
          <form
            onSubmit={handleReassignSubmit}
            className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4"
          >
            <div className="flex items-start justify-between gap-2 border-b border-border-subtle pb-3">
              <div>
                <h3
                  id="reassign-student-title"
                  className="font-display text-lg font-bold text-ink-primary"
                >
                  Reassign Student Class / Section
                </h3>
                <p className="text-xs text-ink-secondary">
                  {reassignStudent.full_name} ({reassignStudent.student_code})
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setReassignStudent(null);
                  setReviewingReassign(false);
                }}
                className="rounded-control p-1 text-ink-muted hover:text-ink-primary"
                aria-label="Close reassign modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="rounded-control border border-border-subtle bg-surface-elevated/60 p-3 text-xs space-y-1">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Current Enrollment
              </p>
              <p className="font-semibold text-ink-primary">
                {reassignStudent.class_name && reassignStudent.section_name
                  ? `${reassignStudent.class_name} (${reassignStudent.class_code}) — ${reassignStudent.section_name}`
                  : 'Currently Unassigned (No Active Class)'}
                {reassignStudent.batch ? ` • Batch ${reassignStudent.batch}` : ''}
              </p>
            </div>

            {!reviewingReassign ? (
              <div className="space-y-3 text-xs">
                <div>
                  <label htmlFor="reassign-year" className="label-text">
                    Destination Academic Year
                  </label>
                  <select
                    id="reassign-year"
                    value={reassignYearId}
                    onChange={(e) => setReassignYearId(e.target.value)}
                    className="select-control"
                  >
                    {structure?.academic_years.map((y) => (
                      <option key={y.id} value={y.id}>
                        {y.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="reassign-class" className="label-text">
                    Destination Class *
                  </label>
                  <select
                    id="reassign-class"
                    required
                    value={reassignClassId}
                    onChange={(e) => {
                      const nextClassId = e.target.value;
                      setReassignClassId(nextClassId);
                      const nextClass = structure?.classes.find(
                        (c) => String(c.id) === nextClassId
                      );
                      setReassignSectionId(
                        nextClass?.sections[0] ? String(nextClass.sections[0].id) : ''
                      );
                    }}
                    className="select-control"
                  >
                    {structure?.classes
                      .filter((c) => c.department_id === reassignStudent.department_id)
                      .map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name} ({c.code})
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="reassign-section" className="label-text">
                    Destination Section *
                  </label>
                  <select
                    id="reassign-section"
                    required
                    value={reassignSectionId}
                    onChange={(e) => setReassignSectionId(e.target.value)}
                    className="select-control"
                  >
                    {reassignSections.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="reassign-batch" className="label-text">
                    Lab Batch (Optional)
                  </label>
                  <input
                    id="reassign-batch"
                    type="text"
                    value={reassignBatch}
                    onChange={(e) => setReassignBatch(e.target.value)}
                    placeholder="e.g. B1"
                    className="input-control"
                  />
                </div>
              </div>
            ) : (
              <div className="rounded-control border border-brand-gold/30 bg-brand-soft/60 p-3.5 text-xs space-y-2">
                <p className="font-semibold text-brand-gold-hover">
                  Confirm Student Reassignment
                </p>
                <p className="text-ink-secondary">
                  Move <strong className="text-ink-primary">{reassignStudent.full_name}</strong> (
                  <span className="font-mono">{reassignStudent.student_code}</span>) to{' '}
                  <strong className="text-ink-primary">
                    {
                      structure?.classes.find((c) => String(c.id) === reassignClassId)?.name
                    }{' '}
                    —{' '}
                    {
                      reassignSections.find((s) => String(s.id) === reassignSectionId)?.name
                    }
                  </strong>
                  {reassignBatch.trim() ? ` (Batch ${reassignBatch.trim().toUpperCase()})` : ''}.
                </p>
                <p className="text-[11px] text-ink-muted">
                  The existing student account stays single (no duplicates created), moves out of
                  the previous class roster, and preserves all historical attendance and academic
                  records.
                </p>
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-border-subtle pt-3">
              {reviewingReassign ? (
                <button
                  type="button"
                  disabled={reassignSubmitting}
                  onClick={() => setReviewingReassign(false)}
                  className="btn-secondary text-xs"
                >
                  Back
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setReassignStudent(null);
                    setReviewingReassign(false);
                  }}
                  className="btn-secondary text-xs"
                >
                  Cancel
                </button>
              )}
              <button
                type="submit"
                disabled={reassignSubmitting || !reassignClassId || !reassignSectionId}
                className="btn-primary text-xs"
              >
                {reassignSubmitting
                  ? 'Saving Reassignment...'
                  : reviewingReassign
                    ? 'Confirm Reassignment'
                    : 'Review & Confirm'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal 3: Confirm Remove Student from Class/Section */}
      {confirmRemoveStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="remove-class-title"
        >
          <div className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4">
            <h3
              id="remove-class-title"
              className="font-display text-lg font-bold text-ink-primary"
            >
              Confirm Remove from Class
            </h3>
            <p className="text-xs leading-relaxed text-ink-secondary">
              You are removing{' '}
              <strong className="text-ink-primary">{confirmRemoveStudent.full_name}</strong> (
              <span className="font-mono">{confirmRemoveStudent.student_code}</span>) from{' '}
              <strong className="text-ink-primary">
                {confirmRemoveStudent.class_name || confirmRemoveStudent.class_code} —{' '}
                {confirmRemoveStudent.section_name}
              </strong>
              .
            </p>
            <div className="rounded-control border border-status-warning/30 bg-status-warning-bg p-3 text-xs text-ink-primary space-y-1">
              <p className="font-semibold text-status-warning">
                Class Enrollment Removal Only (Account Stays Active)
              </p>
              <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-ink-secondary">
                <li>Removes current class and section assignment so they leave active rosters.</li>
                <li>Does NOT delete or deactivate their Student Portal login account.</li>
                <li>Preserves stored face enrollment and all historical attendance records.</li>
              </ul>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => setConfirmRemoveStudent(null)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => void handleConfirmRemoveEnrollment()}
                className="rounded-control bg-status-warning px-3.5 py-2 text-xs font-semibold text-white hover:opacity-95 disabled:opacity-50"
              >
                {lifecycleBusy ? 'Removing...' : 'Confirm Remove from Class'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal 4: Confirm Deactivate / Reactivate Student Account */}
      {confirmStatusTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="student-status-title"
        >
          <div className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4">
            <h3
              id="student-status-title"
              className="font-display text-lg font-bold text-ink-primary"
            >
              {confirmStatusTarget.nextActive
                ? 'Confirm Account Reactivation'
                : 'Confirm Account Deactivation'}
            </h3>
            <p className="text-xs leading-relaxed text-ink-secondary">
              {confirmStatusTarget.nextActive ? 'Reactivate' : 'Deactivate'} Student Portal login
              access for{' '}
              <strong className="text-ink-primary">{confirmStatusTarget.student.full_name}</strong> (
              <span className="font-mono">{confirmStatusTarget.student.student_code}</span>)
              {confirmStatusTarget.student.class_code && confirmStatusTarget.student.section_name
                ? ` enrolled in ${confirmStatusTarget.student.class_code} • ${confirmStatusTarget.student.section_name}`
                : ' (currently unassigned class)'}
              .
            </p>
            <div
              className={`rounded-control border p-3 text-xs space-y-1 ${
                confirmStatusTarget.nextActive
                  ? 'border-status-success/30 bg-status-success-bg'
                  : 'border-status-danger/30 bg-status-danger-bg'
              }`}
            >
              <p
                className={`font-semibold ${
                  confirmStatusTarget.nextActive ? 'text-status-success' : 'text-status-danger'
                }`}
              >
                {confirmStatusTarget.nextActive
                  ? 'Restore Student Login Access'
                  : 'Disable Student Login Access (Profile & Records Preserved)'}
              </p>
              <p className="text-[11px] text-ink-secondary">
                {confirmStatusTarget.nextActive
                  ? 'Restores sign-in access to the Student Portal using their existing profile without modifying class enrollment.'
                  : 'Blocks Student Portal sign-in while keeping the student profile, class assignment, and historical attendance records intact.'}
              </p>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => setConfirmStatusTarget(null)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => void handleConfirmStatusChange()}
                className={`rounded-control px-4 py-2 text-xs font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-50 ${
                  confirmStatusTarget.nextActive ? 'bg-status-success' : 'bg-status-danger'
                }`}
              >
                {lifecycleBusy
                  ? 'Updating...'
                  : confirmStatusTarget.nextActive
                    ? 'Confirm Reactivate Account'
                    : 'Confirm Deactivate Account'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal 5: Strong Two-Step Permanent Student Deletion */}
      {deleteTargetStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-student-title"
        >
          <form
            onSubmit={handleConfirmPermanentDelete}
            className="w-full max-w-lg rounded-card border border-status-danger/40 bg-surface p-6 shadow-xl space-y-4"
          >
            <div className="flex items-start justify-between gap-2 border-b border-border-subtle pb-3">
              <div className="flex items-center gap-2 text-status-danger">
                <Trash2 className="h-5 w-5" />
                <h3 id="delete-student-title" className="font-display text-lg font-bold">
                  Permanently Delete Student
                </h3>
              </div>
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => setDeleteTargetStudent(null)}
                className="rounded-control p-1 text-ink-muted hover:text-ink-primary"
                aria-label="Close permanent delete modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="rounded-control border border-border-subtle bg-surface-elevated/70 p-3.5 text-xs space-y-1">
              <p className="font-semibold text-ink-primary">{deleteTargetStudent.full_name}</p>
              <p className="font-mono text-ink-secondary">
                Student ID: <strong>{deleteTargetStudent.student_code}</strong> •{' '}
                {deleteTargetStudent.email}
              </p>
              <p className="text-ink-secondary">
                Current Enrollment:{' '}
                {deleteTargetStudent.class_name && deleteTargetStudent.section_name
                  ? `${deleteTargetStudent.class_name} — ${deleteTargetStudent.section_name}`
                  : 'Unassigned Class'}
              </p>
            </div>

            <div className="rounded-control border border-status-danger/35 bg-status-danger-bg p-3.5 text-xs space-y-1.5">
              <p className="font-bold text-status-danger">
                Permanent Irreversible Action — Personal Data &amp; Access Removal
              </p>
              <ul className="list-disc pl-4 space-y-1 text-[11px] text-ink-secondary">
                <li>
                  Permanently deletes the student&apos;s user account, login credentials, and
                  profile.
                </li>
                <li>
                  Permanently deletes stored face embeddings, uploaded biometric photos,
                  notifications, and student-specific activity logs.
                </li>
                <li>
                  Retains mandatory institutional attendance tallies (
                  {deleteTargetStudent.attendance_records_count ?? 0} record(s)) in anonymized
                  form with all student personal identifiers removed.
                </li>
                <li>Shared faculty, timetable, class, and other student records remain intact.</li>
              </ul>
            </div>

            <label className="flex items-start gap-2 rounded-control border border-border-subtle p-3 text-xs text-ink-primary cursor-pointer">
              <input
                type="checkbox"
                checked={deleteAcknowledge}
                onChange={(e) => setDeleteAcknowledge(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-border-strong text-status-danger"
              />
              <span>
                I understand this action is permanent and will delete{' '}
                <strong>{deleteTargetStudent.full_name}</strong>&apos;s login account and personal
                biometric data.
              </span>
            </label>

            <div>
              <label htmlFor="confirm-delete-student-code" className="label-text">
                Type Student ID ({deleteTargetStudent.student_code}) to confirm *
              </label>
              <input
                id="confirm-delete-student-code"
                type="text"
                required
                value={deleteConfirmCode}
                onChange={(e) => setDeleteConfirmCode(e.target.value)}
                placeholder={deleteTargetStudent.student_code}
                className="input-control font-mono text-xs"
              />
            </div>

            <div className="flex justify-end gap-2 border-t border-border-subtle pt-3">
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => setDeleteTargetStudent(null)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={
                  lifecycleBusy ||
                  !deleteAcknowledge ||
                  deleteConfirmCode.trim().toUpperCase() !==
                    deleteTargetStudent.student_code.toUpperCase()
                }
                className="inline-flex items-center gap-1.5 rounded-control bg-status-danger px-4 py-2 text-xs font-semibold text-white shadow-sm hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-45"
              >
                <Trash2 className="h-3.5 w-3.5" />
                {lifecycleBusy ? 'Deleting Permanently...' : 'Permanently Delete Student'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
