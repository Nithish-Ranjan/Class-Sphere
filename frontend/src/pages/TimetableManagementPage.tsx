import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  PlusCircle,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Users,
  XCircle,
} from 'lucide-react';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { TimetableDropzone } from '@/components/timetable/TimetableDropzone';
import { TimetableHistorySection } from '@/components/timetable/TimetableHistorySection';
import { TimetableVerificationWorkspace } from '@/components/timetable/TimetableVerificationWorkspace';
import { VerificationReportPanel } from '@/components/timetable/VerificationReportPanel';
import { academicService } from '@/services/academicService';
import { extractApiErrorMessage } from '@/services/api';
import { facultyService } from '@/services/facultyService';
import { timetableService } from '@/services/timetableService';
import { useBackendHealth } from '@/hooks/useBackendHealth';
import {
  AcademicStructure,
  ExtractionJobResponse,
  ExtractionMetadata,
  RecipientDetectionResponse,
  SubjectStaffMappingItem,
  Teacher,
  TimetableEntry,
  TimetableSummary,
  VerificationReport,
} from '@/types';

const FAILURE_CATEGORY_LABELS: Record<string, string> = {
  invalid_api_key: 'Invalid API Key',
  rate_limited: 'Rate Limited',
  service_unavailable: 'Service Unavailable',
  timeout: 'AI Timeout',
  invalid_response: 'Unreadable / Invalid Response',
  cancelled: 'Cancelled',
  internal_error: 'Server Error',
};

export const TimetableManagementPage: React.FC = () => {
  const backendHealth = useBackendHealth(10000);
  const [structure, setStructure] = useState<AcademicStructure | null>(null);
  const [timetables, setTimetables] = useState<TimetableSummary[]>([]);
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Academic assignment form state
  const [academicYearId, setAcademicYearId] = useState<string>('');
  const [semesterId, setSemesterId] = useState<string>('');
  const [departmentId, setDepartmentId] = useState<string>('');
  const [classId, setClassId] = useState<string>('');
  const [sectionId, setSectionId] = useState<string>('');
  const [notes, setNotes] = useState<string>('');

  // File upload state
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);

  // Gemini Extraction + Deterministic Verification state
  const [isExtracting, setIsExtracting] = useState(false);
  const [extractProgress, setExtractProgress] = useState(0);
  const [extractionJob, setExtractionJob] =
    useState<ExtractionJobResponse | null>(null);
  const [extractError, setExtractError] = useState<{
    category?: string | null;
    message: string;
  } | null>(null);
  const [extractionMetadata, setExtractionMetadata] =
    useState<ExtractionMetadata | null>(null);
  const [entries, setEntries] = useState<TimetableEntry[] | null>(null);
  const [subjectStaffMappings, setSubjectStaffMappings] = useState<
    SubjectStaffMappingItem[]
  >([]);
  const [departmentTeachers, setDepartmentTeachers] = useState<Teacher[]>([]);
  const [verificationReport, setVerificationReport] =
    useState<VerificationReport | null>(null);
  const [isEntriesDirty, setIsEntriesDirty] = useState(false);
  const [isRevalidating, setIsRevalidating] = useState(false);
  const [hodApproved, setHodApproved] = useState(false);

  const extractionSubmitLockRef = useRef(false);
  const pollTimerRef = useRef<number | null>(null);

  // Recipient detection state
  const [recipientData, setRecipientData] =
    useState<RecipientDetectionResponse | null>(null);
  const [isDetectingRecipients, setIsDetectingRecipients] = useState(false);
  const [recipientError, setRecipientError] = useState<string | null>(null);

  // Publish & confirmation dialog state
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [isPublishing, setIsPublishing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [publishError, setPublishError] = useState<string | null>(null);
  const [publishSuccess, setPublishSuccess] = useState<string | null>(null);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current !== null) {
      window.clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  const resetVerificationState = useCallback(() => {
    stopPolling();
    extractionSubmitLockRef.current = false;
    setIsExtracting(false);
    setExtractionJob(null);
    setExtractError(null);
    setExtractionMetadata(null);
    setEntries(null);
    setSubjectStaffMappings([]);
    setVerificationReport(null);
    setIsEntriesDirty(false);
    setHodApproved(false);
  }, [stopPolling]);

  const loadWorkspace = useCallback(async () => {
    setIsInitialLoading(true);
    setLoadError(null);
    try {
      const [academicRes, timetableRes] = await Promise.all([
        academicService.getStructure(),
        timetableService.list(),
      ]);
      setStructure(academicRes);
      setTimetables(timetableRes);

      const defaultYear =
        academicRes.academic_years.find((y) => y.is_current) ||
        academicRes.academic_years[0];
      const defaultDept = academicRes.departments[0];

      if (defaultYear) {
        setAcademicYearId(String(defaultYear.id));
        const defaultSem =
          defaultYear.semesters.find((s) => s.is_current) ||
          defaultYear.semesters[0];
        if (defaultSem) setSemesterId(String(defaultSem.id));
      }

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
      setLoadError(
        extractApiErrorMessage(err, 'Failed to load timetable workspace.')
      );
    } finally {
      setIsInitialLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const availableSemesters = useMemo(() => {
    if (!structure || !academicYearId) return [];
    const yr = structure.academic_years.find(
      (item) => String(item.id) === academicYearId
    );
    return yr?.semesters || [];
  }, [structure, academicYearId]);

  const availableClasses = useMemo(() => {
    if (!structure || !departmentId) return [];
    return structure.classes.filter(
      (c) => String(c.department_id) === departmentId
    );
  }, [structure, departmentId]);

  const availableSections = useMemo(() => {
    if (!structure || !classId) return [];
    const cls = availableClasses.find((c) => String(c.id) === classId);
    return cls?.sections || [];
  }, [structure, availableClasses, classId]);

  useEffect(() => {
    if (!departmentId) {
      setDepartmentTeachers([]);
      return;
    }
    let cancelled = false;
    void facultyService
      .list({ department_id: Number(departmentId) })
      .then((res) => {
        if (!cancelled) setDepartmentTeachers(res.items);
      })
      .catch(() => {
        if (!cancelled) setDepartmentTeachers([]);
      });
    return () => {
      cancelled = true;
    };
  }, [departmentId]);

  // Automatic backend recipient detection whenever all 5 academic fields are set
  useEffect(() => {
    if (!academicYearId || !semesterId || !departmentId || !classId || !sectionId) {
      setRecipientData(null);
      setRecipientError(null);
      return;
    }

    let cancelled = false;
    setIsDetectingRecipients(true);
    setRecipientError(null);

    timetableService
      .detectRecipients({
        academic_year_id: Number(academicYearId),
        semester_id: Number(semesterId),
        department_id: Number(departmentId),
        class_id: Number(classId),
        section_id: Number(sectionId),
      })
      .then((res) => {
        if (!cancelled) setRecipientData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setRecipientData(null);
          setRecipientError(
            extractApiErrorMessage(err, 'Unable to detect teacher recipients.')
          );
        }
      })
      .finally(() => {
        if (!cancelled) setIsDetectingRecipients(false);
      });

    return () => {
      cancelled = true;
    };
  }, [academicYearId, semesterId, departmentId, classId, sectionId]);

  // Mark verification stale if academic scope changes after extraction
  useEffect(() => {
    if (entries !== null) {
      setIsEntriesDirty(true);
      setHodApproved(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [academicYearId, semesterId, departmentId, classId, sectionId]);

  const selectedLabels = useMemo(() => {
    const yearLabel =
      structure?.academic_years.find((y) => String(y.id) === academicYearId)
        ?.label || '—';
    const semLabel =
      availableSemesters.find((s) => String(s.id) === semesterId)?.name || '—';
    const deptLabel =
      structure?.departments.find((d) => String(d.id) === departmentId)?.name ||
      '—';
    const classLabel =
      availableClasses.find((c) => String(c.id) === classId)?.name || '—';
    const sectionLabel =
      availableSections.find((s) => String(s.id) === sectionId)?.name || '—';
    return { yearLabel, semLabel, deptLabel, classLabel, sectionLabel };
  }, [
    structure,
    academicYearId,
    semesterId,
    departmentId,
    classId,
    sectionId,
    availableSemesters,
    availableClasses,
    availableSections,
  ]);

  const scopeReady =
    Boolean(academicYearId) &&
    Boolean(semesterId) &&
    Boolean(departmentId) &&
    Boolean(classId) &&
    Boolean(sectionId);

  const canExtract =
    backendHealth.isOnline &&
    scopeReady &&
    Boolean(selectedFile) &&
    !fileError &&
    !isExtracting &&
    !isPublishing;

  const canPublish =
    backendHealth.isOnline &&
    scopeReady &&
    Boolean(selectedFile) &&
    !fileError &&
    !isDetectingRecipients &&
    !recipientError &&
    !isPublishing &&
    !isExtracting &&
    !isRevalidating &&
    !isEntriesDirty &&
    Boolean(verificationReport?.verification_status === 'verified') &&
    Boolean(verificationReport?.can_publish) &&
    hodApproved &&
    (entries?.length || 0) > 0;

  const pollExtractionJob = useCallback(
    async (jobId: string) => {
      try {
        const job = await timetableService.getExtractionJobStatus(jobId);
        setExtractionJob(job);

        if (job.status === 'completed' && job.result) {
          stopPolling();
          extractionSubmitLockRef.current = false;
          setIsExtracting(false);
          setExtractProgress(0);
          setExtractionMetadata(job.result.extraction_metadata);
          setSubjectStaffMappings(
            job.result.extraction_metadata.subject_staff_mappings || []
          );
          setEntries(job.result.entries);
          setVerificationReport(job.result.verification_report);
          setIsEntriesDirty(false);
          return;
        }

        if (job.status === 'failed') {
          stopPolling();
          extractionSubmitLockRef.current = false;
          setIsExtracting(false);
          setExtractProgress(0);
          setExtractError({
            category: job.failure_category,
            message:
              job.error_detail ||
              'Extraction failed. Please retry or enter schedule slots manually.',
          });
          return;
        }

        if (job.status === 'cancelled') {
          stopPolling();
          extractionSubmitLockRef.current = false;
          setIsExtracting(false);
          setExtractProgress(0);
          return;
        }

        pollTimerRef.current = window.setTimeout(() => {
          void pollExtractionJob(jobId);
        }, 1500);
      } catch (err) {
        stopPolling();
        extractionSubmitLockRef.current = false;
        setIsExtracting(false);
        setExtractProgress(0);
        setExtractError({
          category: 'service_unavailable',
          message: extractApiErrorMessage(
            err,
            'Lost connection while checking extraction status. You can retry or enter slots manually.'
          ),
        });
      }
    },
    [stopPolling]
  );

  const handleExtractWithGemini = async () => {
    if (!selectedFile || !scopeReady || extractionSubmitLockRef.current) return;
    extractionSubmitLockRef.current = true;
    stopPolling();
    setIsExtracting(true);
    setExtractProgress(0);
    setExtractError(null);
    setExtractionJob(null);
    setPublishError(null);
    setPublishSuccess(null);
    setHodApproved(false);

    const formData = new FormData();
    formData.append('academic_year_id', academicYearId);
    formData.append('semester_id', semesterId);
    formData.append('department_id', departmentId);
    formData.append('class_id', classId);
    formData.append('section_id', sectionId);
    formData.append('file', selectedFile);

    try {
      const job = await timetableService.startExtractionJob(formData, (pct) =>
        setExtractProgress(pct)
      );
      setExtractionJob(job);

      if (job.status === 'completed' && job.result) {
        extractionSubmitLockRef.current = false;
        setIsExtracting(false);
        setExtractionMetadata(job.result.extraction_metadata);
        setSubjectStaffMappings(
          job.result.extraction_metadata.subject_staff_mappings || []
        );
        setEntries(job.result.entries);
        setVerificationReport(job.result.verification_report);
        setIsEntriesDirty(false);
        return;
      }

      if (job.status === 'failed') {
        extractionSubmitLockRef.current = false;
        setIsExtracting(false);
        setExtractError({
          category: job.failure_category,
          message: job.error_detail || 'Extraction failed.',
        });
        return;
      }

      pollTimerRef.current = window.setTimeout(() => {
        void pollExtractionJob(job.job_id);
      }, 1200);
    } catch (err) {
      extractionSubmitLockRef.current = false;
      setIsExtracting(false);
      setExtractProgress(0);
      setExtractError({
        category: 'service_unavailable',
        message: extractApiErrorMessage(
          err,
          'Unable to start timetable extraction job. You can retry or enter slots manually.'
        ),
      });
    }
  };

  const handleCancelExtraction = async () => {
    stopPolling();
    const activeJobId = extractionJob?.job_id;
    extractionSubmitLockRef.current = false;
    setIsExtracting(false);
    setExtractProgress(0);
    if (activeJobId) {
      try {
        const cancelled = await timetableService.cancelExtractionJob(activeJobId);
        setExtractionJob(cancelled);
      } catch {
        // Already stopped client polling
      }
    }
  };

  const handleStartManualEntry = () => {
    if (!selectedFile || !scopeReady) return;
    setExtractError(null);
    setExtractionMetadata({
      model: 'manual-entry',
      detected_title: null,
      detected_department: null,
      detected_class_section: null,
      extraction_notes:
        'Manual timetable entry mode initiated. Add rows below and click Re-Verify Schedule.',
      unreadable_regions: [],
    });
    const starter: TimetableEntry[] = [
      {
        sort_order: 0,
        day_of_week: 'Monday',
        period_number: 1,
        period_range: '1',
        start_time: '09:00',
        end_time: '10:00',
        subject_name: '',
        subject_code: null,
        teacher_name: recipientData?.recipients[0]?.full_name || '',
        batch: null,
        room: '',
        session_group: null,
        activity_type: 'lecture',
        room_confirmed: true,
        notes: null,
        confidence_status: 'manual',
        needs_manual_review: false,
        review_reason: null,
        row_issues: [],
      },
    ];
    setSubjectStaffMappings([]);
    setEntries(starter);
    setIsEntriesDirty(true);
    setVerificationReport(null);
    setHodApproved(false);
  };

  const handleUpdateEntry = (index: number, patch: Partial<TimetableEntry>) => {
    setEntries((prev) => {
      if (!prev) return prev;
      return prev.map((row, idx) => (idx === index ? { ...row, ...patch } : row));
    });
    setIsEntriesDirty(true);
    setHodApproved(false);
  };

  const handleUpdateMapping = (
    index: number,
    patch: Partial<SubjectStaffMappingItem>
  ) => {
    setSubjectStaffMappings((prev) =>
      prev.map((row, idx) => (idx === index ? { ...row, ...patch } : row))
    );
    setIsEntriesDirty(true);
    setHodApproved(false);
  };

  const handleAddEntry = () => {
    setEntries((prev) => {
      const current = prev || [];
      return [
        ...current,
        {
          sort_order: current.length,
          day_of_week: 'Monday',
          period_number: current.length + 1,
          period_range: String(current.length + 1),
          start_time: '',
          end_time: '',
          subject_name: '',
          subject_code: null,
          teacher_name: '',
          batch: null,
          room: '',
          session_group: null,
          activity_type: 'lecture',
          room_confirmed: true,
          notes: null,
          confidence_status: 'manual',
          needs_manual_review: false,
          review_reason: null,
          row_issues: [],
        },
      ];
    });
    setIsEntriesDirty(true);
    setHodApproved(false);
  };

  const handleRemoveEntry = (index: number) => {
    setEntries((prev) => {
      if (!prev) return prev;
      return prev
        .filter((_, idx) => idx !== index)
        .map((row, idx) => ({ ...row, sort_order: idx }));
    });
    setIsEntriesDirty(true);
    setHodApproved(false);
  };

  const handleRevalidate = async () => {
    if (!entries || !scopeReady) return;
    setIsRevalidating(true);
    setPublishError(null);
    try {
      const result = await timetableService.revalidateEntries({
        academic_year_id: Number(academicYearId),
        semester_id: Number(semesterId),
        department_id: Number(departmentId),
        class_id: Number(classId),
        section_id: Number(sectionId),
        entries: entries.map((e, idx) => ({ ...e, sort_order: idx })),
        subject_staff_mappings: subjectStaffMappings,
      });
      setEntries(result.entries);
      if (result.subject_staff_mappings) {
        setSubjectStaffMappings(result.subject_staff_mappings);
      }
      setVerificationReport(result.verification_report);
      setIsEntriesDirty(false);
      if (result.verification_report.verification_status !== 'verified') {
        setHodApproved(false);
      }
    } catch (err) {
      setPublishError(
        extractApiErrorMessage(err, 'Failed to re-verify timetable schedule.')
      );
    } finally {
      setIsRevalidating(false);
    }
  };

  const handleOpenConfirm = () => {
    setPublishError(null);
    setPublishSuccess(null);
    if (!canPublish) return;
    setConfirmOpen(true);
  };

  const handleConfirmPublish = async () => {
    if (!selectedFile || !entries) return;

    setIsPublishing(true);
    setUploadProgress(0);
    setPublishError(null);

    const formData = new FormData();
    formData.append('academic_year_id', academicYearId);
    formData.append('semester_id', semesterId);
    formData.append('department_id', departmentId);
    formData.append('class_id', classId);
    formData.append('section_id', sectionId);
    formData.append('hod_approved', 'true');
    formData.append(
      'entries_json',
      JSON.stringify(entries.map((e, idx) => ({ ...e, sort_order: idx })))
    );
    if (extractionMetadata) {
      formData.append(
        'extraction_metadata_json',
        JSON.stringify({
          ...extractionMetadata,
          subject_staff_mappings: subjectStaffMappings,
        })
      );
    }
    if (notes.trim()) {
      formData.append('notes', notes.trim());
    }
    formData.append('file', selectedFile);

    try {
      const response = await timetableService.publish(formData, (pct) => {
        setUploadProgress(pct);
      });

      setConfirmOpen(false);
      setSelectedFile(null);
      setNotes('');
      resetVerificationState();
      setPublishSuccess(
        `${response.message} Saved ${response.published_version.entries.length} verified slot(s) and notified ${response.recipient_count} assigned teacher recipient(s).`
      );

      const updatedList = await timetableService.list();
      setTimetables(updatedList);
    } catch (err) {
      setConfirmOpen(false);
      setPublishError(
        extractApiErrorMessage(err, 'Failed to publish timetable.')
      );
    } finally {
      setIsPublishing(false);
      setUploadProgress(0);
    }
  };

  if (isInitialLoading) {
    return <LoadingState label="Loading timetable studio and academic records..." />;
  }

  if (loadError) {
    return <ErrorBanner message={loadError} onRetry={loadWorkspace} />;
  }

  return (
    <div className="space-y-10">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Timetable Management &amp; AI Verification
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            Upload a timetable image or PDF, extract slots with Gemini AI, resolve any
            deterministic conflicts, approve, and publish.
          </p>
        </div>
      </div>

      {publishSuccess && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-card border border-status-success/30 bg-status-success-bg px-5 py-4 text-sm font-medium text-status-success"
        >
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
          <span>{publishSuccess}</span>
        </div>
      )}

      {publishError && <ErrorBanner message={publishError} />}

      {!backendHealth.isOnline && (
        <ErrorBanner
          message="Backend server is unreachable. Timetable extraction, verification, and publishing are disabled until the API connection is restored."
          onRetry={() => void backendHealth.recheck()}
        />
      )}

      {/* Step 1 & 2: Assignment, File Upload, Extraction Trigger, Recipients */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <section className="card-surface p-6 space-y-5">
            <div>
              <h2 className="font-display text-xl font-bold text-ink-primary">
                1. Academic Assignment Details
              </h2>
              <p className="text-xs text-ink-secondary">
                Select the exact academic cohort for this timetable release.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="tt-academic-year" className="label-text">
                  Academic Year *
                </label>
                <select
                  id="tt-academic-year"
                  value={academicYearId}
                  onChange={(e) => {
                    const nextYearId = e.target.value;
                    setAcademicYearId(nextYearId);
                    const yr = structure?.academic_years.find(
                      (y) => String(y.id) === nextYearId
                    );
                    const nextSem =
                      yr?.semesters.find((s) => s.is_current) || yr?.semesters[0];
                    setSemesterId(nextSem ? String(nextSem.id) : '');
                  }}
                  className="select-control"
                >
                  <option value="">Select academic year</option>
                  {structure?.academic_years.map((year) => (
                    <option key={year.id} value={year.id}>
                      {year.label} {year.is_current ? '(Current)' : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="tt-semester" className="label-text">
                  Semester *
                </label>
                <select
                  id="tt-semester"
                  value={semesterId}
                  onChange={(e) => setSemesterId(e.target.value)}
                  disabled={!academicYearId}
                  className="select-control"
                >
                  <option value="">Select semester</option>
                  {availableSemesters.map((sem) => (
                    <option key={sem.id} value={sem.id}>
                      {sem.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="sm:col-span-2">
                <label htmlFor="tt-department" className="label-text">
                  Department *
                </label>
                <select
                  id="tt-department"
                  value={departmentId}
                  onChange={(e) => {
                    const nextDeptId = e.target.value;
                    setDepartmentId(nextDeptId);
                    const nextClasses =
                      structure?.classes.filter(
                        (c) => String(c.department_id) === nextDeptId
                      ) || [];
                    const firstClass = nextClasses[0];
                    setClassId(firstClass ? String(firstClass.id) : '');
                    setSectionId(
                      firstClass?.sections[0]
                        ? String(firstClass.sections[0].id)
                        : ''
                    );
                  }}
                  className="select-control"
                >
                  <option value="">Select department</option>
                  {structure?.departments.map((dept) => (
                    <option key={dept.id} value={dept.id}>
                      {dept.name} ({dept.code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="tt-class" className="label-text">
                  Class *
                </label>
                <select
                  id="tt-class"
                  value={classId}
                  onChange={(e) => {
                    const nextClassId = e.target.value;
                    setClassId(nextClassId);
                    const cls = availableClasses.find(
                      (c) => String(c.id) === nextClassId
                    );
                    setSectionId(
                      cls?.sections[0] ? String(cls.sections[0].id) : ''
                    );
                  }}
                  disabled={!departmentId}
                  className="select-control"
                >
                  <option value="">Select class</option>
                  {availableClasses.map((cls) => (
                    <option key={cls.id} value={cls.id}>
                      {cls.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="tt-section" className="label-text">
                  Section *
                </label>
                <select
                  id="tt-section"
                  value={sectionId}
                  onChange={(e) => setSectionId(e.target.value)}
                  disabled={!classId}
                  className="select-control"
                >
                  <option value="">Select section</option>
                  {availableSections.map((sec) => (
                    <option key={sec.id} value={sec.id}>
                      {sec.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="tt-notes" className="label-text">
                Revision Note (Optional)
              </label>
              <input
                id="tt-notes"
                type="text"
                maxLength={500}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="e.g., Updated Thursday afternoon lab slots"
                className="input-control"
              />
            </div>
          </section>

          <section className="card-surface p-6 space-y-4">
            <div>
              <h2 className="font-display text-xl font-bold text-ink-primary">
                2. Upload &amp; Extract Timetable
              </h2>
              <p className="text-xs text-ink-secondary">
                Upload a timetable image (JPG, JPEG, PNG) or PDF, then run Gemini AI
                reading and deterministic conflict verification.
              </p>
            </div>

            <TimetableDropzone
              selectedFile={selectedFile}
              onFileChange={(file) => {
                setSelectedFile(file);
                setPublishError(null);
                resetVerificationState();
              }}
              validationError={fileError}
              onValidationError={setFileError}
              disabled={isPublishing || isExtracting}
            />

            {extractError && (
              <div
                role="alert"
                className="rounded-control border border-status-danger/30 bg-status-danger-bg p-4 space-y-3 text-status-danger"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider">
                    Extraction Error
                  </span>
                  {extractError.category && (
                    <StatusBadge tone="danger">
                      {FAILURE_CATEGORY_LABELS[extractError.category] ||
                        extractError.category}
                    </StatusBadge>
                  )}
                </div>
                <p className="text-sm font-medium text-ink-primary">
                  {extractError.message}
                </p>
                <div className="flex flex-wrap items-center gap-2.5">
                  {selectedFile && scopeReady && (
                    <button
                      type="button"
                      onClick={() => void handleExtractWithGemini()}
                      disabled={!backendHealth.isOnline || isExtracting}
                      className="btn-secondary text-xs"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Retry Extraction
                    </button>
                  )}
                  {selectedFile && scopeReady && entries === null && (
                    <button
                      type="button"
                      onClick={handleStartManualEntry}
                      className="btn-secondary text-xs"
                    >
                      <PlusCircle className="h-3.5 w-3.5" />
                      Enter Schedule Manually for Verification
                    </button>
                  )}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={() => void handleExtractWithGemini()}
                disabled={!canExtract}
                className="btn-primary px-5 py-2.5 text-sm"
              >
                {isExtracting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Reading &amp; Verifying Timetable...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    <span>
                      {entries ? 'Re-Extract with Gemini AI' : 'Extract & Verify with Gemini AI'}
                    </span>
                  </>
                )}
              </button>

              {isExtracting && (
                <button
                  type="button"
                  onClick={() => void handleCancelExtraction()}
                  className="btn-secondary px-3.5 py-2 text-xs"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Cancel
                </button>
              )}

              {selectedFile && scopeReady && entries === null && (
                <button
                  type="button"
                  onClick={() => {
                    if (isExtracting) {
                      void handleCancelExtraction();
                    }
                    handleStartManualEntry();
                  }}
                  className="btn-ghost text-xs"
                >
                  Or enter slots manually
                </button>
              )}
            </div>

            {isExtracting && (
              <div className="rounded-control border border-brand-gold/30 bg-brand-soft/45 p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-ink-primary">
                    {extractionJob?.status_message ||
                      'Uploading timetable and starting AI extraction job...'}
                  </span>
                  <StatusBadge tone="gold">
                    {extractionJob?.status
                      ? extractionJob.status.toUpperCase()
                      : `UPLOADING ${extractProgress}%`}
                  </StatusBadge>
                </div>
                {extractionJob && (
                  <p className="text-[11px] font-mono text-ink-muted">
                    Job {extractionJob.job_id.slice(0, 8)}
                    {extractionJob.model_used ? ` • Model: ${extractionJob.model_used}` : ''}
                    {extractionJob.attempts > 0 ? ` • Attempt ${extractionJob.attempts}` : ''}
                  </p>
                )}
                <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className="h-full rounded-full bg-brand-gold transition-all duration-300"
                    style={{
                      width:
                        extractionJob?.status === 'validating'
                          ? '88%'
                          : extractionJob?.status === 'extracting'
                            ? '65%'
                            : extractionJob?.status === 'preprocessing'
                              ? '40%'
                              : `${Math.max(15, extractProgress)}%`,
                    }}
                  />
                </div>
              </div>
            )}

            {isPublishing && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs font-medium text-ink-secondary">
                  <span>Saving verified schedule and publishing...</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className="h-full rounded-full bg-brand-amber transition-all duration-200"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </section>
        </div>

        {/* Right 5 Columns: Recipient Detection & Gated Publish Summary */}
        <div className="space-y-6 lg:col-span-5">
          <section className="card-surface p-6 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="font-display text-xl font-bold text-ink-primary">
                  3. Teacher Recipients
                </h2>
                <p className="text-xs text-ink-secondary">
                  Automatically matched from assigned instructors in PostgreSQL
                </p>
              </div>
              {recipientData && (
                <StatusBadge
                  tone={recipientData.recipient_count > 0 ? 'success' : 'warning'}
                >
                  <Users className="h-3.5 w-3.5" />
                  {recipientData.recipient_count} Recipient
                  {recipientData.recipient_count === 1 ? '' : 's'}
                </StatusBadge>
              )}
            </div>

            {isDetectingRecipients && (
              <div className="flex items-center gap-2.5 rounded-control border border-border-subtle bg-surface-elevated px-4 py-4 text-sm text-ink-secondary">
                <Loader2 className="h-4 w-4 animate-spin text-brand-gold-hover" />
                <span>Detecting assigned faculty for this section...</span>
              </div>
            )}

            {recipientError && <ErrorBanner message={recipientError} />}

            {!isDetectingRecipients && !recipientError && !recipientData && (
              <p className="rounded-control border border-border-subtle bg-surface-elevated/60 px-4 py-4 text-xs text-ink-muted">
                Complete all academic fields on the left to preview recipient teachers.
              </p>
            )}

            {!isDetectingRecipients &&
              !recipientError &&
              recipientData &&
              recipientData.recipient_count === 0 && (
                <div className="rounded-control border border-status-warning/35 bg-status-warning-bg p-4 text-sm text-status-warning space-y-1.5">
                  <div className="flex items-center gap-2 font-semibold">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>No teachers assigned to this class/section</span>
                  </div>
                  <p className="text-xs leading-relaxed">
                    Zero teachers are mapped to {recipientData.class_name} —{' '}
                    {recipientData.section_name}. Note that deterministic verification
                    requires every scheduled teacher to be assigned to this section.
                  </p>
                </div>
              )}

            {!isDetectingRecipients &&
              !recipientError &&
              recipientData &&
              recipientData.recipient_count > 0 && (
                <ul className="divide-y divide-border-subtle rounded-control border border-border-subtle bg-surface-elevated/35">
                  {recipientData.recipients.map((rec) => (
                    <li key={rec.teacher_id} className="px-4 py-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-ink-primary">
                          {rec.full_name}
                        </span>
                        <span className="font-mono text-[11px] text-ink-muted">
                          {rec.teacher_code}
                        </span>
                      </div>
                      <p className="text-xs text-brand-gold-hover">{rec.designation}</p>
                      <p className="mt-1 text-xs text-ink-secondary">
                        Subjects: {rec.subjects.join(', ')}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
          </section>

          {/* Pre-Publish Gate & HOD Approval Card */}
          <section className="card-surface p-6 space-y-4 bg-gradient-to-b from-surface to-surface-elevated/50">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-lg font-bold text-ink-primary">
                Approval &amp; Publish Gate
              </h2>
              {verificationReport ? (
                <StatusBadge
                  tone={
                    isEntriesDirty
                      ? 'warning'
                      : verificationReport.verification_status === 'verified'
                        ? 'success'
                        : verificationReport.verification_status === 'needs_correction'
                          ? 'warning'
                          : 'danger'
                  }
                >
                  {isEntriesDirty
                    ? 'Needs Re-Verify'
                    : verificationReport.verification_status === 'verified'
                      ? 'Verified'
                      : verificationReport.verification_status === 'needs_correction'
                        ? 'Needs correction'
                        : 'Blocked'}
                </StatusBadge>
              ) : (
                <StatusBadge tone="neutral">Not Verified</StatusBadge>
              )}
            </div>

            <dl className="space-y-2 text-xs">
              <div className="flex justify-between gap-4 border-b border-border-subtle pb-1.5">
                <dt className="text-ink-muted">Academic Year</dt>
                <dd className="font-semibold text-ink-primary text-right">
                  {selectedLabels.yearLabel}
                </dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-border-subtle pb-1.5">
                <dt className="text-ink-muted">Semester</dt>
                <dd className="font-semibold text-ink-primary text-right">
                  {selectedLabels.semLabel}
                </dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-border-subtle pb-1.5">
                <dt className="text-ink-muted">Department</dt>
                <dd className="font-semibold text-ink-primary text-right">
                  {selectedLabels.deptLabel}
                </dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-border-subtle pb-1.5">
                <dt className="text-ink-muted">Class &amp; Section</dt>
                <dd className="font-semibold text-ink-primary text-right">
                  {selectedLabels.classLabel} • {selectedLabels.sectionLabel}
                </dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-border-subtle pb-1.5">
                <dt className="text-ink-muted">Selected File</dt>
                <dd className="font-semibold text-ink-primary text-right truncate max-w-[200px]">
                  {selectedFile ? selectedFile.name : 'No file selected'}
                </dd>
              </div>
              <div className="flex justify-between gap-4 border-b border-border-subtle pb-1.5">
                <dt className="text-ink-muted">Verified Slots</dt>
                <dd className="font-semibold text-ink-primary text-right">
                  {entries ? `${entries.length} Slot(s)` : 'Run extraction first'}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-muted">Teacher Recipients</dt>
                <dd className="font-semibold text-ink-primary text-right">
                  {recipientData ? `${recipientData.recipient_count} Instructor(s)` : '—'}
                </dd>
              </div>
            </dl>

            {/* HOD Approval Checkbox */}
            <label
              className={`flex items-start gap-2.5 rounded-control border p-3 text-xs transition-colors ${
                verificationReport?.verification_status === 'verified' && !isEntriesDirty
                  ? 'border-brand-gold/40 bg-brand-soft/35 cursor-pointer text-ink-primary'
                  : 'border-border-subtle bg-surface-elevated/40 cursor-not-allowed text-ink-muted'
              }`}
            >
              <input
                type="checkbox"
                checked={hodApproved}
                disabled={
                  !verificationReport ||
                  verificationReport.verification_status !== 'verified' ||
                  isEntriesDirty
                }
                onChange={(e) => setHodApproved(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-border-strong accent-brand-gold"
              />
              <span className="leading-relaxed">
                <strong className="inline-flex items-center gap-1">
                  <ShieldCheck className="h-3.5 w-3.5 text-brand-gold-hover" />
                  HOD Verification Approval:
                </strong>{' '}
                I confirm that the structured schedule matches the original file and is
                ready to publish.
              </span>
            </label>

            <button
              type="button"
              onClick={handleOpenConfirm}
              disabled={!canPublish}
              className="btn-accent w-full py-3 text-sm font-semibold"
            >
              <Send className="h-4 w-4" />
              <span>
                {!backendHealth.isOnline
                  ? 'Backend Offline — Publishing Disabled'
                  : 'Publish Verified Timetable'}
              </span>
            </button>
          </section>
        </div>
      </div>

      {/* Verification Report & Side-by-Side Workspace */}
      {verificationReport && (
        <VerificationReportPanel
          report={verificationReport}
          isDirty={isEntriesDirty}
        />
      )}

      {selectedFile && entries !== null && (
        <TimetableVerificationWorkspace
          file={selectedFile}
          entries={entries}
          extractionMetadata={extractionMetadata}
          subjectStaffMappings={subjectStaffMappings}
          suggestedTeachers={recipientData?.recipients || []}
          departmentTeachers={departmentTeachers}
          isDirty={isEntriesDirty}
          isRevalidating={isRevalidating || !backendHealth.isOnline}
          onUpdateEntry={handleUpdateEntry}
          onUpdateMapping={handleUpdateMapping}
          onAddEntry={handleAddEntry}
          onRemoveEntry={handleRemoveEntry}
          onRevalidate={() => void handleRevalidate()}
        />
      )}

      {/* Publication History & Versions */}
      <TimetableHistorySection timetables={timetables} />

      {/* Confirmation Dialog */}
      <ConfirmDialog
        open={confirmOpen}
        title="Confirm Verified Timetable Publication"
        description="Please review the verified academic details and recipient count before publishing."
        confirmLabel={isPublishing ? 'Publishing...' : 'Confirm & Publish'}
        cancelLabel="Cancel"
        isSubmitting={isPublishing || !backendHealth.isOnline}
        onConfirm={() => void handleConfirmPublish()}
        onCancel={() => setConfirmOpen(false)}
      >
        <div className="space-y-3 text-sm">
          <div className="rounded-control border border-border-subtle bg-surface-elevated/60 p-4 space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-ink-muted">Academic Year:</span>
              <span className="font-semibold text-ink-primary">
                {selectedLabels.yearLabel}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-muted">Semester:</span>
              <span className="font-semibold text-ink-primary">
                {selectedLabels.semLabel}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-muted">Department:</span>
              <span className="font-semibold text-ink-primary">
                {selectedLabels.deptLabel}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-muted">Class &amp; Section:</span>
              <span className="font-semibold text-ink-primary">
                {selectedLabels.classLabel} — {selectedLabels.sectionLabel}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-muted">Original File:</span>
              <span className="font-semibold text-ink-primary">
                {selectedFile?.name}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-muted">Verified Schedule Slots:</span>
              <span className="font-semibold text-status-success">
                {entries?.length ?? 0} Verified Entry/Entries
              </span>
            </div>
            <div className="flex justify-between border-t border-border-subtle pt-2">
              <span className="text-ink-muted">Matched Recipients:</span>
              <span className="font-bold text-brand-gold-hover">
                {recipientData?.recipient_count ?? 0} Teacher(s)
              </span>
            </div>
          </div>
          <p className="text-xs text-ink-secondary">
            The corrected structured schedule, original file, and verification report will
            be saved permanently, and previous versions will be preserved.
          </p>
        </div>
      </ConfirmDialog>
    </div>
  );
};
