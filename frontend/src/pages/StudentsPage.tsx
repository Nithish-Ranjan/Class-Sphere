import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowRightLeft,
  CheckCircle2,
  Eye,
  GraduationCap,
  Loader2,
  Pencil,
  Power,
  Search,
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
import {
  formatAcademicYear,
  formatClassLabel,
  formatClassSection,
  formatSectionLabel,
} from '@/utils/formatters';

export const StudentsPage: React.FC = () => {
  const [structure, setStructure] = useState<AcademicStructure | null>(null);
  const [students, setStudents] = useState<StudentProfile[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [filterClassId, setFilterClassId] = useState('');
  const [filterSectionLetter, setFilterSectionLetter] = useState('');
  const [filterStatus, setFilterStatus] = useState<'all' | 'active' | 'unassigned' | 'inactive'>('all');

  const [actionBanner, setActionBanner] = useState<{
    tone: 'success' | 'error';
    text: string;
  } | null>(null);

  // Register Student Modal state
  const [createOpen, setCreateOpen] = useState(false);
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

  // Lifecycle management modals
  const [detailStudent, setDetailStudent] = useState<StudentProfile | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [editStudent, setEditStudent] = useState<StudentProfile | null>(null);
  const [editName, setEditName] = useState('');
  const [editCode, setEditCode] = useState('');
  const [editEmail, setEditEmail] = useState('');
  const [editBatch, setEditBatch] = useState('');
  const [editManualOnly, setEditManualOnly] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const [reassignStudent, setReassignStudent] = useState<StudentProfile | null>(null);
  const [reassignYearId, setReassignYearId] = useState('');
  const [reassignClassId, setReassignClassId] = useState('');
  const [reassignSectionId, setReassignSectionId] = useState('');
  const [reassignBatch, setReassignBatch] = useState('');
  const [reviewingReassign, setReviewingReassign] = useState(false);

  const [confirmRemoveStudent, setConfirmRemoveStudent] = useState<StudentProfile | null>(null);
  const [confirmStatusTarget, setConfirmStatusTarget] = useState<{
    student: StudentProfile;
    nextActive: boolean;
  } | null>(null);
  const [deleteTargetStudent, setDeleteTargetStudent] = useState<StudentProfile | null>(null);
  const [deleteAcknowledge, setDeleteAcknowledge] = useState(false);
  const [deleteConfirmCode, setDeleteConfirmCode] = useState('');
  const [lifecycleBusy, setLifecycleBusy] = useState(false);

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
        academicRes.academic_years.find((y) => y.is_current) || academicRes.academic_years[0];
      const defaultDept = academicRes.departments[0];
      if (defaultYear) setAcademicYearId(String(defaultYear.id));
      if (defaultDept) {
        setDepartmentId(String(defaultDept.id));
        const deptClasses = academicRes.classes.filter((c) => c.department_id === defaultDept.id);
        const preferredClass = deptClasses.find((c) => c.code === '5') || deptClasses[0];
        if (preferredClass) {
          setClassId(String(preferredClass.id));
          const preferredSec =
            preferredClass.sections.find((s) => s.name.toUpperCase() === 'B') ||
            preferredClass.sections[0];
          if (preferredSec) setSectionId(String(preferredSec.id));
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

  const availableClasses = useMemo(() => {
    if (!structure || !departmentId) return [];
    return structure.classes.filter((c) => String(c.department_id) === departmentId);
  }, [structure, departmentId]);

  const availableSections = useMemo(() => {
    if (!classId) return [];
    return availableClasses.find((c) => String(c.id) === classId)?.sections || [];
  }, [availableClasses, classId]);

  const reassignSections = useMemo(() => {
    if (!structure || !reassignClassId) return [];
    return structure.classes.find((c) => String(c.id) === reassignClassId)?.sections || [];
  }, [structure, reassignClassId]);

  const filteredStudents = useMemo(() => {
    const q = search.trim().toLowerCase();
    return students.filter((s) => {
      if (filterClassId && String(s.class_id ?? '') !== filterClassId) return false;
      if (filterSectionLetter) {
        const secNorm = (s.section_name || '').replace(/^section\s+/i, '').trim().toUpperCase();
        if (secNorm !== filterSectionLetter) return false;
      }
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
  }, [students, filterClassId, filterSectionLetter, filterStatus, search]);

  const replaceStudentInState = (updated: StudentProfile) => {
    setStudents((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    if (detailStudent?.id === updated.id) {
      setDetailStudent(updated);
    }
  };

  const refreshStudentsOnly = async () => {
    const res = await studentService.list();
    setStudents(res.items);
  };

  const openDetailModal = async (stu: StudentProfile) => {
    setDetailStudent(stu);
    setDetailLoading(true);
    try {
      const fresh = await studentService.getDetail(stu.id);
      replaceStudentInState(fresh);
    } catch {
      // Keep current snapshot if refresh fails
    } finally {
      setDetailLoading(false);
    }
  };

  const openEditModal = (stu: StudentProfile) => {
    setEditName(stu.full_name);
    setEditCode(stu.student_code);
    setEditEmail(stu.email);
    setEditBatch(stu.batch || '');
    setEditManualOnly(stu.manual_attendance_only);
    setEditError(null);
    setEditStudent(stu);
  };

  const openReassignModal = (stu: StudentProfile) => {
    const targetYear =
      structure?.academic_years.find((y) => y.is_current)?.id ||
      stu.academic_year_id ||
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

  const handleCreateStudent = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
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
        'Please complete all required fields (password must be at least 8 characters).'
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
      await refreshStudentsOnly();
      setStudentCode('');
      setFullName('');
      setEmail('');
      setPassword('');
      setBatch('');
      setManualOnly(false);
      setCreateOpen(false);
      setActionBanner({
        tone: 'success',
        text: `Registered ${created.full_name} (${created.student_code}) in ${formatClassSection(
          created.class_code || created.class_name,
          created.section_name
        )}.`,
      });
    } catch (err) {
      setSubmitError(extractApiErrorMessage(err, 'Unable to register student account.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEditSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editStudent) return;
    setLifecycleBusy(true);
    setEditError(null);
    try {
      const res = await studentService.update(editStudent.id, {
        full_name: editName.trim(),
        student_code: editCode.trim(),
        email: editEmail.trim(),
        batch: editBatch.trim(),
        manual_attendance_only: editManualOnly,
      });
      replaceStudentInState(res.student);
      setEditStudent(null);
      setActionBanner({ tone: 'success', text: res.message });
    } catch (err) {
      setEditError(extractApiErrorMessage(err, 'Unable to save student details.'));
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
    setLifecycleBusy(true);
    setActionBanner(null);
    try {
      const res = await studentService.reassign(reassignStudent.id, {
        academic_year_id: reassignYearId ? Number(reassignYearId) : undefined,
        class_id: Number(reassignClassId),
        section_id: Number(reassignSectionId),
        batch: reassignBatch.trim() ? reassignBatch.trim() : null,
      });
      await refreshStudentsOnly();
      replaceStudentInState(res.student);
      setActionBanner({ tone: 'success', text: res.message });
      setReassignStudent(null);
      setReviewingReassign(false);
    } catch (err) {
      setActionBanner({
        tone: 'error',
        text: extractApiErrorMessage(err, 'Failed to reassign student class/section.'),
      });
    } finally {
      setLifecycleBusy(false);
    }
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
      if (detailStudent?.id === deleteTargetStudent.id) setDetailStudent(null);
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

  if (isLoading) {
    return <LoadingState label="Loading Student Management..." />;
  }

  if (loadError) {
    return <ErrorBanner message={loadError} onRetry={() => void loadData()} />;
  }

  const currentAcademicYearLabel = formatAcademicYear(
    structure?.academic_years.find((y) => y.is_current)?.label
  );

  return (
    <div className="space-y-6">
      {/* Minimalistic Header */}
      <section className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
            AY {currentAcademicYearLabel} • Student Directory
          </p>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Student Management
          </h1>
          <p className="text-sm text-ink-secondary">
            View, edit, reassign across Classes 1–8 and Sections A–C, manage access, or remove
            students.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setSubmitError(null);
            setCreateOpen(true);
          }}
          className="btn-primary text-xs self-start sm:self-auto"
        >
          <UserPlus className="h-4 w-4" />
          Register Student
        </button>
      </section>

      {actionBanner && (
        <div
          role={actionBanner.tone === 'error' ? 'alert' : 'status'}
          className={`flex items-start justify-between gap-2 rounded-card border px-4 py-3 text-xs font-medium ${
            actionBanner.tone === 'success'
              ? 'border-status-success/30 bg-status-success-bg text-status-success'
              : 'border-status-danger/30 bg-status-danger-bg text-status-danger'
          }`}
        >
          <span className="inline-flex items-center gap-2">
            {actionBanner.tone === 'success' && <CheckCircle2 className="h-4 w-4 shrink-0" />}
            {actionBanner.text}
          </span>
          <button
            type="button"
            onClick={() => setActionBanner(null)}
            className="text-current opacity-70 hover:opacity-100"
            aria-label="Dismiss notification"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Search & Filter Toolbar */}
      <section className="card-surface p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
          <div className="relative lg:col-span-5">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
            <input
              type="text"
              aria-label="Search students by name, ID, or email"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by student name, ID, or email..."
              className="input-control min-h-[40px] py-2 pl-9 text-xs"
            />
          </div>

          <select
            aria-label="Filter by class"
            value={filterClassId}
            onChange={(e) => setFilterClassId(e.target.value)}
            className="select-control min-h-[40px] py-2 text-xs lg:col-span-2"
          >
            <option value="">All Classes (1–8)</option>
            {structure?.classes.map((c) => (
              <option key={c.id} value={c.id}>
                {formatClassLabel(c.code || c.name)}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by section"
            value={filterSectionLetter}
            onChange={(e) => setFilterSectionLetter(e.target.value)}
            className="select-control min-h-[40px] py-2 text-xs lg:col-span-2"
          >
            <option value="">All Sections</option>
            <option value="A">Section A</option>
            <option value="B">Section B</option>
            <option value="C">Section C</option>
          </select>

          <select
            aria-label="Filter by status"
            value={filterStatus}
            onChange={(e) =>
              setFilterStatus(e.target.value as 'all' | 'active' | 'unassigned' | 'inactive')
            }
            className="select-control min-h-[40px] py-2 text-xs lg:col-span-3"
          >
            <option value="all">All Account Statuses</option>
            <option value="active">Active &amp; Enrolled</option>
            <option value="unassigned">Unassigned Class</option>
            <option value="inactive">Deactivated</option>
          </select>
        </div>
      </section>

      {/* Full-Width Student List */}
      <section className="card-surface overflow-hidden">
        <div className="flex items-center justify-between border-b border-border-subtle px-5 py-3.5">
          <div className="flex items-center gap-2">
            <GraduationCap className="h-4 w-4 text-brand-gold-hover" />
            <h2 className="font-display text-base font-bold text-ink-primary">
              Students ({filteredStudents.length})
            </h2>
          </div>
          {(search || filterClassId || filterSectionLetter || filterStatus !== 'all') && (
            <button
              type="button"
              onClick={() => {
                setSearch('');
                setFilterClassId('');
                setFilterSectionLetter('');
                setFilterStatus('all');
              }}
              className="text-xs font-semibold text-brand-gold-hover hover:underline"
            >
              Clear filters
            </button>
          )}
        </div>

        {filteredStudents.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={<GraduationCap className="h-6 w-6" />}
              title="No matching students"
              description="Adjust your search filters or register a new student account."
            />
          </div>
        ) : (
          <>
            {/* Mobile Cards */}
            <div className="divide-y divide-border-subtle md:hidden">
              {filteredStudents.map((stu) => (
                <article key={stu.id} className="p-4 space-y-3 text-xs">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-ink-primary truncate">
                        {stu.full_name}
                      </p>
                      <p className="font-mono text-[11px] text-ink-muted">
                        {stu.student_code}
                        {stu.batch ? ` • Batch ${stu.batch}` : ''}
                      </p>
                    </div>
                    {stu.is_active ? (
                      stu.class_id === null ? (
                        <StatusBadge tone="warning">Unassigned</StatusBadge>
                      ) : (
                        <StatusBadge tone="success">Active</StatusBadge>
                      )
                    ) : (
                      <StatusBadge tone="danger">Deactivated</StatusBadge>
                    )}
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-[11px] rounded-control bg-surface-elevated/60 px-3 py-2">
                    <div>
                      <span className="text-ink-muted">Class</span>
                      <p className="font-semibold text-ink-primary">
                        {stu.class_code || stu.class_name
                          ? formatClassLabel(stu.class_code || stu.class_name)
                          : 'Unassigned'}
                      </p>
                    </div>
                    <div>
                      <span className="text-ink-muted">Section</span>
                      <p className="font-semibold text-ink-primary">
                        {stu.section_name ? formatSectionLabel(stu.section_name) : 'Unassigned'}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      onClick={() => void openDetailModal(stu)}
                      className="btn-secondary min-h-[34px] px-2.5 py-1 text-[11px]"
                    >
                      <Eye className="h-3 w-3" />
                      View
                    </button>
                    <button
                      type="button"
                      onClick={() => openEditModal(stu)}
                      className="btn-secondary min-h-[34px] px-2.5 py-1 text-[11px]"
                    >
                      <Pencil className="h-3 w-3" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => openReassignModal(stu)}
                      className="btn-secondary min-h-[34px] px-2.5 py-1 text-[11px]"
                    >
                      <ArrowRightLeft className="h-3 w-3" />
                      Reassign
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmStatusTarget({ student: stu, nextActive: !stu.is_active })
                      }
                      className={`btn-secondary min-h-[34px] px-2.5 py-1 text-[11px] ${
                        stu.is_active ? 'text-status-warning' : 'text-status-success'
                      }`}
                    >
                      <Power className="h-3 w-3" />
                      {stu.is_active ? 'Deactivate' : 'Reactivate'}
                    </button>
                    <button
                      type="button"
                      onClick={() => openPermanentDeleteModal(stu)}
                      className="btn-secondary min-h-[34px] px-2.5 py-1 text-[11px] text-status-danger border-status-danger/30"
                    >
                      <Trash2 className="h-3 w-3" />
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>

            {/* Desktop Table */}
            <div className="hidden md:block overflow-x-auto">
              <table className="min-w-full divide-y divide-border-subtle text-xs">
                <thead className="bg-surface-elevated/70 text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                  <tr>
                    <th className="px-5 py-3">Student Name</th>
                    <th className="px-4 py-3">Student ID</th>
                    <th className="px-4 py-3">Class</th>
                    <th className="px-4 py-3">Section</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle bg-surface">
                  {filteredStudents.map((stu) => (
                    <tr
                      key={stu.id}
                      className={`hover:bg-surface-elevated/35 transition-colors ${
                        !stu.is_active ? 'bg-surface-muted/25' : ''
                      }`}
                    >
                      <td className="px-5 py-3.5">
                        <p className="font-semibold text-ink-primary">{stu.full_name}</p>
                        <p className="text-[11px] text-ink-muted">{stu.email}</p>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span className="font-mono font-semibold text-ink-primary">
                          {stu.student_code}
                        </span>
                        {stu.batch && (
                          <span className="ml-1.5 rounded bg-brand-soft px-1.5 py-0.5 text-[10px] font-semibold text-brand-gold-hover">
                            {stu.batch}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap font-medium text-ink-primary">
                        {stu.class_code || stu.class_name
                          ? formatClassLabel(stu.class_code || stu.class_name)
                          : '—'}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap font-medium text-ink-secondary">
                        {stu.section_name ? formatSectionLabel(stu.section_name) : '—'}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          {!stu.is_active ? (
                            <StatusBadge tone="danger">Deactivated</StatusBadge>
                          ) : stu.class_id === null ? (
                            <StatusBadge tone="warning">Unassigned</StatusBadge>
                          ) : (
                            <StatusBadge tone="success">Active</StatusBadge>
                          )}
                          {stu.face_enrollment_status === 'enrolled' && (
                            <StatusBadge tone="info">Face Ready</StatusBadge>
                          )}
                        </div>
                      </td>
                      <td className="px-5 py-3.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => void openDetailModal(stu)}
                            className="inline-flex items-center gap-1 rounded-control border border-border-subtle px-2.5 py-1.5 text-[11px] font-medium text-ink-secondary hover:bg-surface-elevated hover:text-ink-primary"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            View
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditModal(stu)}
                            className="inline-flex items-center gap-1 rounded-control border border-border-subtle px-2.5 py-1.5 text-[11px] font-medium text-ink-secondary hover:bg-surface-elevated hover:text-ink-primary"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => openReassignModal(stu)}
                            className="inline-flex items-center gap-1 rounded-control border border-border-subtle px-2.5 py-1.5 text-[11px] font-medium text-ink-secondary hover:bg-surface-elevated hover:text-ink-primary"
                          >
                            <ArrowRightLeft className="h-3.5 w-3.5" />
                            Reassign
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setConfirmStatusTarget({
                                student: stu,
                                nextActive: !stu.is_active,
                              })
                            }
                            className={`inline-flex items-center gap-1 rounded-control border px-2.5 py-1.5 text-[11px] font-medium ${
                              stu.is_active
                                ? 'border-status-warning/35 text-status-warning hover:bg-status-warning-bg'
                                : 'border-status-success/35 text-status-success hover:bg-status-success-bg'
                            }`}
                          >
                            <Power className="h-3.5 w-3.5" />
                            {stu.is_active ? 'Deactivate' : 'Reactivate'}
                          </button>
                          <button
                            type="button"
                            onClick={() => openPermanentDeleteModal(stu)}
                            aria-label={`Delete ${stu.full_name}`}
                            className="inline-flex items-center gap-1 rounded-control border border-status-danger/35 px-2.5 py-1.5 text-[11px] font-semibold text-status-danger hover:bg-status-danger-bg"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Delete
                          </button>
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

      {/* Register Student Modal */}
      {createOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="register-student-title"
        >
          <form
            onSubmit={handleCreateStudent}
            className="w-full max-w-lg rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between border-b border-border-subtle pb-3">
              <div>
                <h2
                  id="register-student-title"
                  className="font-display text-lg font-bold text-ink-primary"
                >
                  Register New Student
                </h2>
                <p className="text-xs text-ink-muted">
                  AY {currentAcademicYearLabel} • Classes 1–8 • Sections A, B, C
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="rounded-control p-1 text-ink-muted hover:text-ink-primary"
                aria-label="Close registration modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {submitError && (
              <div
                role="alert"
                className="rounded-control border border-status-danger/30 bg-status-danger-bg px-3.5 py-2.5 text-xs text-status-danger"
              >
                {submitError}
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="stu-code" className="label-text">
                  Student ID / USN *
                </label>
                <input
                  id="stu-code"
                  type="text"
                  required
                  placeholder="3BR24CS101"
                  value={studentCode}
                  onChange={(e) => setStudentCode(e.target.value)}
                  className="input-control text-xs"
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
                  className="input-control text-xs"
                />
              </div>

              <div className="sm:col-span-2">
                <label htmlFor="stu-name" className="label-text">
                  Full Name *
                </label>
                <input
                  id="stu-name"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="input-control text-xs"
                />
              </div>

              <div className="sm:col-span-2">
                <label htmlFor="stu-email" className="label-text">
                  Email Address *
                </label>
                <input
                  id="stu-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-control text-xs"
                />
              </div>

              <div className="sm:col-span-2">
                <label htmlFor="stu-pass" className="label-text">
                  Initial Password (min 8 characters) *
                </label>
                <input
                  id="stu-pass"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-control text-xs"
                />
              </div>

              <div>
                <label htmlFor="stu-class" className="label-text">
                  Class (1–8) *
                </label>
                <select
                  id="stu-class"
                  value={classId}
                  onChange={(e) => {
                    const nextId = e.target.value;
                    setClassId(nextId);
                    const cls = availableClasses.find((c) => String(c.id) === nextId);
                    setSectionId(cls?.sections[0] ? String(cls.sections[0].id) : '');
                  }}
                  className="select-control text-xs"
                >
                  {availableClasses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {formatClassLabel(c.code || c.name)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="stu-section" className="label-text">
                  Section (A, B, C) *
                </label>
                <select
                  id="stu-section"
                  value={sectionId}
                  onChange={(e) => setSectionId(e.target.value)}
                  className="select-control text-xs"
                >
                  {availableSections.map((s) => (
                    <option key={s.id} value={s.id}>
                      {formatSectionLabel(s.name)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-ink-secondary cursor-pointer">
              <input
                type="checkbox"
                checked={manualOnly}
                onChange={(e) => setManualOnly(e.target.checked)}
                className="h-4 w-4 rounded border-border-strong"
              />
              Use manual attendance alternative (skip face enrollment)
            </label>

            <div className="flex justify-end gap-2 border-t border-border-subtle pt-3">
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={isSubmitting} className="btn-primary text-xs">
                {isSubmitting ? 'Registering...' : 'Register Student'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* View Student Details Modal */}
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
                className="rounded-control p-1 text-ink-muted hover:text-ink-primary"
                aria-label="Close student details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {detailLoading ? (
              <div className="flex items-center gap-2 py-4 text-xs text-ink-secondary">
                <Loader2 className="h-4 w-4 animate-spin" />
                Refreshing record...
              </div>
            ) : (
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] uppercase tracking-wide text-ink-muted">
                    Academic Year
                  </dt>
                  <dd className="mt-1 font-semibold text-ink-primary">
                    {formatAcademicYear(detailStudent.academic_year_label)}
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] uppercase tracking-wide text-ink-muted">
                    Class &amp; Section
                  </dt>
                  <dd className="mt-1 font-semibold text-ink-primary">
                    {detailStudent.class_code && detailStudent.section_name
                      ? formatClassSection(detailStudent.class_code, detailStudent.section_name)
                      : 'Unassigned'}
                  </dd>
                </div>
                <div className="rounded-control bg-surface-elevated/60 p-3">
                  <dt className="text-[11px] uppercase tracking-wide text-ink-muted">
                    Account Status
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
                  <dt className="text-[11px] uppercase tracking-wide text-ink-muted">
                    Attendance History
                  </dt>
                  <dd className="mt-1 font-semibold text-ink-primary">
                    {detailStudent.attendance_records_count ?? 0} record(s)
                  </dd>
                </div>
              </dl>
            )}

            <div className="grid gap-2 border-t border-border-subtle pt-3 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => {
                  const target = detailStudent;
                  setDetailStudent(null);
                  openEditModal(target);
                }}
                className="btn-secondary justify-start text-xs"
              >
                <Pencil className="h-3.5 w-3.5" />
                Edit Student
              </button>
              <button
                type="button"
                onClick={() => {
                  const target = detailStudent;
                  setDetailStudent(null);
                  openReassignModal(target);
                }}
                className="btn-secondary justify-start text-xs"
              >
                <ArrowRightLeft className="h-3.5 w-3.5" />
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
                  setConfirmStatusTarget({ student: target, nextActive: !target.is_active });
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
                className="btn-secondary justify-start text-xs text-status-danger border-status-danger/30 sm:col-span-2"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Permanently Delete Student
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Student Details Modal */}
      {editStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-student-title"
        >
          <form
            onSubmit={handleEditSubmit}
            className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4"
          >
            <div className="flex items-start justify-between border-b border-border-subtle pb-3">
              <div>
                <h3 id="edit-student-title" className="font-display text-lg font-bold text-ink-primary">
                  Edit Student Profile
                </h3>
                <p className="text-xs text-ink-muted">{editStudent.student_code}</p>
              </div>
              <button
                type="button"
                onClick={() => setEditStudent(null)}
                className="rounded-control p-1 text-ink-muted hover:text-ink-primary"
                aria-label="Close edit modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {editError && (
              <div
                role="alert"
                className="rounded-control border border-status-danger/30 bg-status-danger-bg px-3 py-2 text-xs text-status-danger"
              >
                {editError}
              </div>
            )}

            <div className="space-y-3 text-xs">
              <div>
                <label htmlFor="edit-name" className="label-text">
                  Full Name *
                </label>
                <input
                  id="edit-name"
                  type="text"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="input-control"
                />
              </div>
              <div>
                <label htmlFor="edit-code" className="label-text">
                  Student ID *
                </label>
                <input
                  id="edit-code"
                  type="text"
                  required
                  value={editCode}
                  onChange={(e) => setEditCode(e.target.value)}
                  className="input-control font-mono"
                />
              </div>
              <div>
                <label htmlFor="edit-email" className="label-text">
                  Email Address *
                </label>
                <input
                  id="edit-email"
                  type="email"
                  required
                  value={editEmail}
                  onChange={(e) => setEditEmail(e.target.value)}
                  className="input-control"
                />
              </div>
              <div>
                <label htmlFor="edit-batch" className="label-text">
                  Lab Batch (Optional)
                </label>
                <input
                  id="edit-batch"
                  type="text"
                  value={editBatch}
                  onChange={(e) => setEditBatch(e.target.value)}
                  className="input-control"
                />
              </div>
              <label className="flex items-center gap-2 text-ink-secondary cursor-pointer">
                <input
                  type="checkbox"
                  checked={editManualOnly}
                  onChange={(e) => setEditManualOnly(e.target.checked)}
                  className="h-4 w-4 rounded border-border-strong"
                />
                Manual attendance alternative
              </label>
            </div>

            <div className="flex justify-end gap-2 border-t border-border-subtle pt-3">
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => setEditStudent(null)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={lifecycleBusy} className="btn-primary text-xs">
                {lifecycleBusy ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Reassign Student Modal */}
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
            <div className="flex items-start justify-between border-b border-border-subtle pb-3">
              <div>
                <h3
                  id="reassign-student-title"
                  className="font-display text-lg font-bold text-ink-primary"
                >
                  Reassign Student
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

            <div className="rounded-control border border-border-subtle bg-surface-elevated/60 p-3 text-xs">
              <p className="text-[11px] uppercase tracking-wide text-ink-muted">Current Class</p>
              <p className="font-semibold text-ink-primary mt-0.5">
                {reassignStudent.class_code && reassignStudent.section_name
                  ? formatClassSection(reassignStudent.class_code, reassignStudent.section_name)
                  : 'Unassigned'}
              </p>
            </div>

            {!reviewingReassign ? (
              <div className="grid gap-3 sm:grid-cols-2 text-xs">
                <div>
                  <label htmlFor="reassign-class" className="label-text">
                    Destination Class *
                  </label>
                  <select
                    id="reassign-class"
                    required
                    value={reassignClassId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setReassignClassId(nextId);
                      const cls = structure?.classes.find((c) => String(c.id) === nextId);
                      setReassignSectionId(cls?.sections[0] ? String(cls.sections[0].id) : '');
                    }}
                    className="select-control"
                  >
                    {structure?.classes
                      .filter((c) => c.department_id === reassignStudent.department_id)
                      .map((c) => (
                        <option key={c.id} value={c.id}>
                          {formatClassLabel(c.code || c.name)}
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
                        {formatSectionLabel(s.name)}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label htmlFor="reassign-batch" className="label-text">
                    Lab Batch (Optional)
                  </label>
                  <input
                    id="reassign-batch"
                    type="text"
                    value={reassignBatch}
                    onChange={(e) => setReassignBatch(e.target.value)}
                    placeholder="e.g. B2"
                    className="input-control"
                  />
                </div>
              </div>
            ) : (
              <div className="rounded-control border border-brand-gold/30 bg-brand-soft/60 p-3.5 text-xs space-y-1.5">
                <p className="font-semibold text-brand-gold-hover">Confirm Reassignment</p>
                <p className="text-ink-secondary">
                  Move <strong className="text-ink-primary">{reassignStudent.full_name}</strong> to{' '}
                  <strong className="text-ink-primary">
                    {formatClassSection(
                      structure?.classes.find((c) => String(c.id) === reassignClassId)?.code,
                      reassignSections.find((s) => String(s.id) === reassignSectionId)?.name
                    )}
                  </strong>
                  . Historical attendance and academic records are preserved.
                </p>
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-border-subtle pt-3">
              {reviewingReassign ? (
                <button
                  type="button"
                  disabled={lifecycleBusy}
                  onClick={() => setReviewingReassign(false)}
                  className="btn-secondary text-xs"
                >
                  Back
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setReassignStudent(null)}
                  className="btn-secondary text-xs"
                >
                  Cancel
                </button>
              )}
              <button type="submit" disabled={lifecycleBusy} className="btn-primary text-xs">
                {lifecycleBusy
                  ? 'Saving...'
                  : reviewingReassign
                    ? 'Confirm Reassignment'
                    : 'Review & Confirm'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Remove from Class Confirmation Modal */}
      {confirmRemoveStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4">
            <h3 className="font-display text-lg font-bold text-ink-primary">Remove from Class</h3>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Remove <strong className="text-ink-primary">{confirmRemoveStudent.full_name}</strong> (
              {confirmRemoveStudent.student_code}) from{' '}
              <strong className="text-ink-primary">
                {formatClassSection(
                  confirmRemoveStudent.class_code,
                  confirmRemoveStudent.section_name
                )}
              </strong>
              ? Their login account, face enrollment, and attendance history remain preserved.
            </p>
            <div className="flex justify-end gap-2">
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
                className="rounded-control bg-status-warning px-4 py-2 text-xs font-semibold text-white hover:opacity-95"
              >
                {lifecycleBusy ? 'Removing...' : 'Confirm Remove'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Deactivate / Reactivate Modal */}
      {confirmStatusTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-card border border-border-subtle bg-surface p-6 shadow-xl space-y-4">
            <h3 className="font-display text-lg font-bold text-ink-primary">
              {confirmStatusTarget.nextActive ? 'Reactivate Account' : 'Deactivate Account'}
            </h3>
            <p className="text-xs text-ink-secondary leading-relaxed">
              {confirmStatusTarget.nextActive ? 'Restore' : 'Disable'} Student Portal login access
              for{' '}
              <strong className="text-ink-primary">{confirmStatusTarget.student.full_name}</strong> (
              {confirmStatusTarget.student.student_code}). Profile, class assignment, and historical
              attendance records remain preserved.
            </p>
            <div className="flex justify-end gap-2">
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
                className={`rounded-control px-4 py-2 text-xs font-semibold text-white shadow-sm hover:opacity-95 ${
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

      {/* Permanent Delete Two-Step Confirmation Modal */}
      {deleteTargetStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleConfirmPermanentDelete}
            className="w-full max-w-md rounded-card border border-status-danger/40 bg-surface p-6 shadow-xl space-y-4"
          >
            <div className="flex items-start justify-between border-b border-border-subtle pb-3">
              <div className="flex items-center gap-2 text-status-danger">
                <Trash2 className="h-5 w-5" />
                <h3 className="font-display text-lg font-bold">Permanently Delete Student</h3>
              </div>
              <button
                type="button"
                onClick={() => setDeleteTargetStudent(null)}
                className="rounded-control p-1 text-ink-muted hover:text-ink-primary"
                aria-label="Close delete modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="rounded-control bg-surface-elevated/70 p-3 text-xs space-y-0.5">
              <p className="font-semibold text-ink-primary">{deleteTargetStudent.full_name}</p>
              <p className="font-mono text-ink-secondary">{deleteTargetStudent.student_code}</p>
              <p className="text-ink-muted">
                {deleteTargetStudent.class_code && deleteTargetStudent.section_name
                  ? formatClassSection(
                      deleteTargetStudent.class_code,
                      deleteTargetStudent.section_name
                    )
                  : 'Unassigned'}
              </p>
            </div>

            <p className="rounded-control border border-status-danger/30 bg-status-danger-bg p-3 text-[11px] text-ink-secondary leading-relaxed">
              This permanently removes the student account, login credentials, face embeddings,
              stored biometric images, and personal activity data. Retained historical attendance
              records ({deleteTargetStudent.attendance_records_count ?? 0}) are anonymized.
            </p>

            <label className="flex items-start gap-2 text-xs text-ink-primary cursor-pointer">
              <input
                type="checkbox"
                checked={deleteAcknowledge}
                onChange={(e) => setDeleteAcknowledge(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-border-strong"
              />
              <span>I understand deletion is permanent and cannot be undone.</span>
            </label>

            <div>
              <label htmlFor="delete-confirm-id" className="label-text">
                Type Student ID ({deleteTargetStudent.student_code}) to confirm *
              </label>
              <input
                id="delete-confirm-id"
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
                className="rounded-control bg-status-danger px-4 py-2 text-xs font-semibold text-white hover:opacity-95 disabled:opacity-45"
              >
                {lifecycleBusy ? 'Deleting...' : 'Permanently Delete Student'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
