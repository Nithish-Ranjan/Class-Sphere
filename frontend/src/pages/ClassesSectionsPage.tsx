import React, { useCallback, useEffect, useState } from 'react';
import { BookOpen, Building2, Calendar, CheckCircle2, Layers, Users } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { academicService } from '@/services/academicService';
import { extractApiErrorMessage } from '@/services/api';
import { timetableService } from '@/services/timetableService';
import { AcademicStructure, RecipientDetectionResponse } from '@/types';

export const ClassesSectionsPage: React.FC = () => {
  const [structure, setStructure] = useState<AcademicStructure | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedYearId, setSelectedYearId] = useState<string>('');
  const [selectedSemesterId, setSelectedSemesterId] = useState<string>('');
  const [selectedSectionPair, setSelectedSectionPair] = useState<{
    departmentId: number;
    classId: number;
    sectionId: number;
  } | null>(null);

  const [recipientPreview, setRecipientPreview] =
    useState<RecipientDetectionResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const loadStructure = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await academicService.getStructure();
      setStructure(data);
      const currentYear =
        data.academic_years.find((y) => y.is_current) || data.academic_years[0];
      if (currentYear) {
        setSelectedYearId(String(currentYear.id));
        const currentSem =
          currentYear.semesters.find((s) => s.is_current) || currentYear.semesters[0];
        if (currentSem) {
          setSelectedSemesterId(String(currentSem.id));
        }
      }
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load academic structure.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStructure();
  }, [loadStructure]);

  const inspectSectionTeachers = async (
    departmentId: number,
    classId: number,
    sectionId: number
  ) => {
    if (!selectedYearId || !selectedSemesterId) {
      setPreviewError('Academic year and semester must be selected to inspect faculty assignments.');
      return;
    }
    setSelectedSectionPair({ departmentId, classId, sectionId });
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const result = await timetableService.detectRecipients({
        academic_year_id: Number(selectedYearId),
        semester_id: Number(selectedSemesterId),
        department_id: departmentId,
        class_id: classId,
        section_id: sectionId,
      });
      setRecipientPreview(result);
    } catch (err) {
      setPreviewError(extractApiErrorMessage(err, 'Unable to load assigned teachers.'));
      setRecipientPreview(null);
    } finally {
      setPreviewLoading(false);
    }
  };

  if (isLoading) {
    return <LoadingState label="Loading academic years, classes, and sections..." />;
  }

  if (error) {
    return <ErrorBanner message={error} onRetry={loadStructure} />;
  }

  if (!structure || structure.classes.length === 0) {
    return (
      <EmptyState
        icon={<BookOpen className="h-6 w-6" />}
        title="No academic structure configured"
        description="Academic years, classes, and sections have not been set up in the database yet."
      />
    );
  }

  const activeYear = structure.academic_years.find((y) => String(y.id) === selectedYearId);
  const yearSemesters = activeYear?.semesters || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Classes &amp; Sections
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            Explore academic years, semesters, departments, and section-level faculty
            coverage.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {structure.departments.map((dept) => (
            <StatusBadge key={dept.id} tone="gold">
              <Building2 className="h-3.5 w-3.5" />
              {dept.name} ({dept.code})
            </StatusBadge>
          ))}
        </div>
      </div>

      {/* Academic Year & Semester Filter */}
      <div className="card-surface p-5">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="academic-year-view" className="label-text">
              Academic Year
            </label>
            <select
              id="academic-year-view"
              value={selectedYearId}
              onChange={(e) => {
                const yrId = e.target.value;
                setSelectedYearId(yrId);
                const yr = structure.academic_years.find((item) => String(item.id) === yrId);
                const firstSem = yr?.semesters.find((s) => s.is_current) || yr?.semesters[0];
                setSelectedSemesterId(firstSem ? String(firstSem.id) : '');
                setRecipientPreview(null);
                setSelectedSectionPair(null);
              }}
              className="select-control"
            >
              {structure.academic_years.map((year) => (
                <option key={year.id} value={year.id}>
                  {year.label} {year.is_current ? '(Current)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="semester-view" className="label-text">
              Semester
            </label>
            <select
              id="semester-view"
              value={selectedSemesterId}
              onChange={(e) => {
                setSelectedSemesterId(e.target.value);
                setRecipientPreview(null);
                setSelectedSectionPair(null);
              }}
              className="select-control"
            >
              {yearSemesters.length === 0 ? (
                <option value="">No semesters available</option>
              ) : (
                yearSemesters.map((sem) => (
                  <option key={sem.id} value={sem.id}>
                    {sem.name} {sem.is_current ? '(Active)' : ''}
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="sm:col-span-2 flex items-end">
            <div className="w-full rounded-control border border-border-subtle bg-surface-elevated px-4 py-2.5 text-xs text-ink-secondary flex items-center gap-2">
              <Calendar className="h-4 w-4 text-brand-gold-hover shrink-0" />
              <span>
                Click any section card below to verify its assigned faculty from PostgreSQL.
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Classes & Sections Grid */}
      <div className="grid gap-5 lg:grid-cols-2">
        {structure.classes.map((cls) => (
          <section key={cls.id} className="card-surface p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="font-display text-xl font-bold text-ink-primary">
                    {cls.name}
                  </h2>
                  <span className="rounded-md bg-brand-soft px-2 py-0.5 font-mono text-xs font-semibold text-brand-gold-hover">
                    {cls.code}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-ink-muted">
                  {cls.department_name || 'Department'} • Year Level {cls.year_level}
                </p>
              </div>
              <StatusBadge tone="neutral">
                <Layers className="h-3.5 w-3.5" />
                {cls.sections.length} Section(s)
              </StatusBadge>
            </div>

            {cls.sections.length === 0 ? (
              <p className="text-sm italic text-ink-muted">
                No sections configured for this class yet.
              </p>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {cls.sections.map((section) => {
                  const isSelected =
                    selectedSectionPair?.classId === cls.id &&
                    selectedSectionPair?.sectionId === section.id;
                  return (
                    <button
                      key={section.id}
                      type="button"
                      onClick={() =>
                        void inspectSectionTeachers(cls.department_id, cls.id, section.id)
                      }
                      className={`rounded-control border p-3.5 text-left transition-all ${
                        isSelected
                          ? 'border-brand-gold bg-brand-soft/60 shadow-sm'
                          : 'border-border-subtle bg-surface-elevated/60 hover:border-brand-gold/60 hover:bg-surface-elevated'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-ink-primary">
                          {section.name}
                        </span>
                        {isSelected && (
                          <CheckCircle2 className="h-4 w-4 text-brand-gold-hover" />
                        )}
                      </div>
                      <p className="mt-1 text-xs text-ink-secondary">
                        Capacity: {section.capacity} students
                      </p>
                    </button>
                  );
                })}
              </div>
            )}
          </section>
        ))}
      </div>

      {/* Selected Section Teacher Assignment Inspector */}
      {selectedSectionPair && (
        <section className="card-surface p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-3">
            <h2 className="font-display text-lg font-bold text-ink-primary flex items-center gap-2">
              <Users className="h-5 w-5 text-brand-gold-hover" />
              Assigned Teachers for Selected Section
            </h2>
            {recipientPreview && (
              <StatusBadge tone={recipientPreview.recipient_count > 0 ? 'success' : 'warning'}>
                {recipientPreview.recipient_count} Assigned Instructor(s)
              </StatusBadge>
            )}
          </div>

          {previewLoading && <LoadingState label="Checking assigned instructors..." />}
          {previewError && <div className="mt-4"><ErrorBanner message={previewError} /></div>}

          {!previewLoading && !previewError && recipientPreview && (
            <div className="mt-4">
              <p className="text-xs text-ink-secondary mb-3">
                Scope: <strong className="text-ink-primary">{recipientPreview.class_name}</strong> —{' '}
                <strong className="text-ink-primary">{recipientPreview.section_name}</strong> (
                {recipientPreview.academic_year_label}, {recipientPreview.semester_name})
              </p>

              {recipientPreview.recipients.length === 0 ? (
                <div className="rounded-control border border-status-warning/30 bg-status-warning-bg px-4 py-3 text-sm text-status-warning">
                  No teachers are currently assigned to this class and section for the selected
                  semester.
                </div>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {recipientPreview.recipients.map((rec) => (
                    <div
                      key={rec.teacher_id}
                      className="rounded-control border border-border-subtle bg-surface-elevated/70 p-3.5"
                    >
                      <p className="text-sm font-semibold text-ink-primary">{rec.full_name}</p>
                      <p className="text-xs text-ink-muted font-mono">{rec.teacher_code}</p>
                      <p className="mt-1 text-xs text-brand-gold-hover">{rec.designation}</p>
                      <p className="mt-2 text-xs text-ink-secondary">
                        Subjects: {rec.subjects.join(', ')}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
};
