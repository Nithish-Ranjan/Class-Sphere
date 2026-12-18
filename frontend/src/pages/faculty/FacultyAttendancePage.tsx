import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Lock,
  Play,
  RefreshCw,
  Upload,
  Video,
} from 'lucide-react';
import { ClassroomDetectionViewer } from '@/components/attendance/ClassroomDetectionViewer';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { attendanceService } from '@/services/attendanceService';
import { facultyPortalService } from '@/services/facultyPortalService';
import {
  AttendanceRecord,
  AttendanceSession,
  AttendanceSessionDetail,
  FacultyTimetableResponse,
} from '@/types';

function statusBadgeTone(status: string): 'success' | 'warning' | 'danger' | 'neutral' {
  if (status === 'present') return 'success';
  if (status === 'not_sure') return 'warning';
  if (status === 'absent') return 'danger';
  return 'neutral';
}

function statusLabel(status: string, classroomUploaded = false): string {
  if (status === 'present') return 'PRESENT';
  if (status === 'not_sure') return 'NOT SURE — MANUAL REVIEW';
  if (status === 'absent') return 'ABSENT';
  return classroomUploaded ? 'PENDING ABSENCE' : 'PENDING';
}

function enrollmentLabel(rec: AttendanceRecord): string {
  if (rec.manual_attendance_only) return 'Manual Alternative';
  if (rec.face_enrollment_status === 'enrolled') return 'Reference Enrolled';
  return 'Not Enrolled';
}

export const FacultyAttendancePage: React.FC = () => {
  const [timetable, setTimetable] = useState<FacultyTimetableResponse | null>(null);
  const [sessions, setSessions] = useState<AttendanceSession[]>([]);
  const [activeSession, setActiveSession] = useState<AttendanceSessionDetail | null>(null);

  const [selectedSource, setSelectedSource] = useState<string>('');
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  const [isStarting, setIsStarting] = useState(false);
  const [isUploadingClassroom, setIsUploadingClassroom] = useState(false);
  const [isClosing, setIsClosing] = useState(false);

  // Faculty live camera capture for classroom photograph
  const [cameraOpen, setCameraOpen] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  // Manual review state
  const [reviewingRecord, setReviewingRecord] = useState<AttendanceRecord | null>(null);
  const [reviewStatus, setReviewStatus] = useState<'present' | 'absent'>('present');
  const [reviewReason, setReviewReason] = useState('');
  const [isSubmittingReview, setIsSubmittingReview] = useState(false);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraOpen(false);
  }, []);

  useEffect(() => {
    return () => stopCamera();
  }, [stopCamera]);

  const loadWorkspace = useCallback(async (keepSessionId?: number) => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const [ttRes, sessRes] = await Promise.all([
        facultyPortalService.getTimetable(),
        attendanceService.listFacultySessions(),
      ]);
      setTimetable(ttRes);
      setSessions(sessRes);

      if (ttRes.slots.length > 0 && !selectedSource) {
        setSelectedSource(`slot:${ttRes.slots[0].entry_id}`);
      } else if (ttRes.assignments.length > 0 && !selectedSource) {
        setSelectedSource(`assign:${ttRes.assignments[0].assignment_id}`);
      }

      const targetId = keepSessionId || sessRes[0]?.id;
      if (targetId) {
        const detail = await attendanceService.getSessionDetail(targetId);
        setActiveSession(detail);
      } else {
        setActiveSession(null);
      }
    } catch (err) {
      setLoadError(extractApiErrorMessage(err, 'Failed to load Attendance workspace.'));
    } finally {
      setIsLoading(false);
    }
  }, [selectedSource]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const handleSelectSession = async (sessionId: number) => {
    setActionError(null);
    setActionMessage(null);
    stopCamera();
    try {
      const detail = await attendanceService.getSessionDetail(sessionId);
      setActiveSession(detail);
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Unable to load session details.'));
    }
  };

  const handleStartAttendance = async () => {
    if (!selectedSource) return;
    setActionError(null);
    setActionMessage(null);
    setIsStarting(true);
    try {
      const [kind, rawId] = selectedSource.split(':');
      const created = await attendanceService.startSession(
        kind === 'slot'
          ? { timetable_entry_id: Number(rawId) }
          : { assignment_id: Number(rawId) }
      );
      setActiveSession(created);
      const updatedList = await attendanceService.listFacultySessions();
      setSessions(updatedList);
      setActionMessage(
        `Attendance session opened for ${created.subject_name} (${created.class_code} • ${created.section_name}). Capture or upload a classroom photograph to match registered students.`
      );
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Unable to start attendance session.'));
    } finally {
      setIsStarting(false);
    }
  };

  const handleClassroomUpload = async (file: File | null) => {
    if (!file || !activeSession) return;
    setActionError(null);
    setActionMessage(null);
    setIsUploadingClassroom(true);
    try {
      const res = await attendanceService.uploadClassroomPhoto(activeSession.id, file);
      setActiveSession(res.session);
      setActionMessage(res.message);
      const updatedList = await attendanceService.listFacultySessions();
      setSessions(updatedList);
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Classroom photo verification failed.'));
    } finally {
      setIsUploadingClassroom(false);
    }
  };

  const handleStartCamera = async () => {
    setActionError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1920 }, height: { ideal: 1080 } },
      });
      streamRef.current = stream;
      setCameraOpen(true);
      window.setTimeout(() => {
        if (videoRef.current) videoRef.current.srcObject = stream;
      }, 50);
    } catch {
      setActionError('Unable to access camera. Use Upload Classroom Photo instead.');
    }
  };

  const handleCaptureClassroom = () => {
    if (!videoRef.current || !activeSession) return;
    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], `classroom_${Date.now()}.jpg`, {
          type: 'image/jpeg',
        });
        stopCamera();
        void handleClassroomUpload(file);
      },
      'image/jpeg',
      0.94
    );
  };

  const handleCloseAttendance = async () => {
    if (!activeSession) return;
    setActionError(null);
    setActionMessage(null);
    stopCamera();
    setIsClosing(true);
    try {
      const closed = await attendanceService.closeSession(activeSession.id);
      setActiveSession(closed);
      const updatedList = await attendanceService.listFacultySessions();
      setSessions(updatedList);
      setActionMessage(
        `Attendance closed. Unmatched students were marked Absent; ${closed.not_sure_count} manual review case(s) remain.`
      );
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Unable to close attendance session.'));
    } finally {
      setIsClosing(false);
    }
  };

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewingRecord || !activeSession || reviewReason.trim().length < 3) return;
    setIsSubmittingReview(true);
    setActionError(null);
    try {
      const updatedRecord = await attendanceService.reviewRecord(reviewingRecord.id, {
        final_status: reviewStatus,
        correction_reason: reviewReason.trim(),
      });
      setActiveSession((prev) =>
        prev
          ? {
              ...prev,
              records: prev.records.map((r) =>
                r.id === updatedRecord.id ? updatedRecord : r
              ),
            }
          : prev
      );
      const refreshedDetail = await attendanceService.getSessionDetail(activeSession.id);
      setActiveSession(refreshedDetail);
      const updatedList = await attendanceService.listFacultySessions();
      setSessions(updatedList);
      setReviewingRecord(null);
      setReviewReason('');
      setActionMessage(
        `Updated ${updatedRecord.student_name} (${updatedRecord.student_code}) to ${updatedRecord.final_status.toUpperCase()}.`
      );
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Failed to save manual review correction.'));
    } finally {
      setIsSubmittingReview(false);
    }
  };

  if (isLoading) return <LoadingState label="Loading Faculty Attendance module..." />;
  if (loadError || !timetable) {
    return (
      <ErrorBanner
        message={loadError || 'Unable to load attendance workspace.'}
        onRetry={() => void loadWorkspace()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-highlight">
          Classroom Face Detection Attendance (YOLOv8 + ArcFace Local CPU)
        </span>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
          Class Attendance Sessions
        </h1>
        <p className="text-sm text-ink-secondary">
          Open an attendance session for your scheduled class or assignment, capture or upload a
          classroom photograph, inspect detected faces visually, review uncertain matches, and close
          attendance.
        </p>
      </section>

      {/* Start New Attendance Session */}
      <section className="card-surface p-5 space-y-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-end">
          <div className="flex-1">
            <label htmlFor="att-slot" className="label-text">
              Select Assigned Class / Timetable Slot
            </label>
            <select
              id="att-slot"
              value={selectedSource}
              onChange={(e) => setSelectedSource(e.target.value)}
              className="select-control"
            >
              {timetable.slots.map((s) => (
                <option key={`slot:${s.entry_id}`} value={`slot:${s.entry_id}`}>
                  {s.day_of_week} {s.start_time}–{s.end_time} • {s.subject_name} ({s.class_code}{' '}
                  {s.section_name}
                  {s.batch ? ` • Batch ${s.batch}` : ''})
                </option>
              ))}
              {timetable.assignments.map((a) => (
                <option key={`assign:${a.assignment_id}`} value={`assign:${a.assignment_id}`}>
                  Assignment: {a.subject_name} ({a.class_code} • {a.section_name} —{' '}
                  {a.student_count} student(s))
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            disabled={!selectedSource || isStarting}
            onClick={() => void handleStartAttendance()}
            className="btn-primary py-2.5 px-5 text-sm shrink-0"
          >
            <Play className="h-4 w-4" />
            <span>{isStarting ? 'Starting Session...' : 'Start Attendance'}</span>
          </button>
        </div>

        <p className="text-[11px] text-ink-muted">
          Students enroll their reference face once in the Student Portal. Only matches exceeding
          85% calibrated confidence are marked Present automatically; uncertain or occluded faces are
          highlighted for manual faculty review.
        </p>
      </section>

      {actionError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-control border border-status-danger/35 bg-status-danger-bg px-4 py-3 text-xs font-medium text-status-danger"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {actionMessage && (
        <div className="flex items-start gap-2.5 rounded-control border border-status-success/35 bg-status-success-bg px-4 py-3 text-xs font-medium text-status-success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{actionMessage}</span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Session History Selector */}
        <aside className="card-surface p-5 space-y-3 lg:col-span-4">
          <div className="flex items-center justify-between border-b border-border-subtle pb-2.5">
            <h2 className="font-display text-base font-bold text-ink-primary">
              Sessions ({sessions.length})
            </h2>
            <button
              type="button"
              onClick={() => void loadWorkspace(activeSession?.id)}
              className="btn-ghost px-2 py-1 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
          </div>

          {sessions.length === 0 ? (
            <p className="text-xs text-ink-secondary py-4">
              No attendance sessions started yet.
            </p>
          ) : (
            <ul className="space-y-2 max-h-[540px] overflow-y-auto">
              {sessions.map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => void handleSelectSession(s.id)}
                    className={`w-full text-left rounded-control border p-3 text-xs transition-colors ${
                      activeSession?.id === s.id
                        ? 'border-brand-gold bg-brand-soft/65'
                        : 'border-border-subtle bg-surface-elevated/40 hover:bg-surface-elevated'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink-primary truncate">
                        {s.subject_name}
                      </span>
                      <StatusBadge tone={s.status === 'open' ? 'success' : 'neutral'}>
                        {s.status.toUpperCase()}
                      </StatusBadge>
                    </div>
                    <p className="text-ink-secondary mt-0.5">
                      {s.class_code} • {s.section_name}
                      {s.batch ? ` [${s.batch}]` : ''} • {s.session_date}
                    </p>
                    <p className="mt-1 font-mono text-[11px] text-ink-muted">
                      P:{s.present_count} | NS:{s.not_sure_count} | A:{s.absent_count} | Pend:
                      {s.pending_count}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        {/* Right: Active Session Detail & Visual Face Detection */}
        <section className="card-surface p-6 space-y-5 lg:col-span-8">
          {!activeSession ? (
            <EmptyState
              icon={<ClipboardCheck className="h-6 w-6" />}
              title="No active attendance session selected"
              description="Start an attendance session above or select a session from the history panel."
            />
          ) : (
            <>
              <div className="flex flex-col gap-3 border-b border-border-subtle pb-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-display text-xl font-bold text-ink-primary">
                      {activeSession.subject_name}
                    </h2>
                    <StatusBadge tone={activeSession.status === 'open' ? 'success' : 'neutral'}>
                      {activeSession.status === 'open' ? 'WINDOW OPEN' : 'CLOSED'}
                    </StatusBadge>
                  </div>
                  <p className="text-xs text-ink-secondary mt-0.5">
                    {activeSession.class_name} • {activeSession.section_name}
                    {activeSession.batch ? ` • Batch ${activeSession.batch}` : ''} •{' '}
                    {activeSession.session_date}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {activeSession.status === 'open' && (
                    <>
                      <button
                        type="button"
                        disabled={isUploadingClassroom}
                        onClick={() => void handleStartCamera()}
                        className="btn-secondary px-3 py-2 text-xs"
                      >
                        <Video className="h-4 w-4" />
                        Capture Photo
                      </button>

                      <label className="btn-secondary px-3.5 py-2 text-xs cursor-pointer">
                        <Camera className="h-4 w-4" />
                        <span>
                          {isUploadingClassroom
                            ? 'Detecting Faces...'
                            : activeSession.classroom_photo_uploaded
                              ? 'Replace Classroom Photo'
                              : 'Upload Classroom Photo'}
                        </span>
                        <input
                          type="file"
                          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                          disabled={isUploadingClassroom}
                          className="sr-only"
                          onChange={(e) => {
                            const f = e.target.files?.[0] || null;
                            void handleClassroomUpload(f);
                            e.target.value = '';
                          }}
                        />
                      </label>

                      <button
                        type="button"
                        disabled={isClosing}
                        onClick={() => void handleCloseAttendance()}
                        className="btn-accent px-3.5 py-2 text-xs"
                      >
                        <Lock className="h-3.5 w-3.5" />
                        <span>{isClosing ? 'Closing...' : 'Close Attendance'}</span>
                      </button>
                    </>
                  )}
                </div>
              </div>

              {cameraOpen && (
                <div className="space-y-2 rounded-control border border-border-strong bg-surface-elevated p-4">
                  <video
                    ref={videoRef}
                    autoPlay
                    playsInline
                    muted
                    className="w-full max-h-[380px] rounded-md bg-black object-contain"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={handleCaptureClassroom}
                      disabled={isUploadingClassroom}
                      className="btn-primary text-xs"
                    >
                      <Camera className="h-4 w-4" />
                      Capture &amp; Detect Faces
                    </button>
                    <button type="button" onClick={stopCamera} className="btn-ghost text-xs">
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {/* Simple Attendance Summary Strip */}
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-xs">
                <div className="rounded-control border border-border-subtle bg-surface-elevated/45 px-3 py-2">
                  <p className="text-[11px] uppercase tracking-wider text-ink-muted">Roster</p>
                  <p className="font-display text-lg font-bold text-ink-primary">
                    {activeSession.total_students}
                  </p>
                </div>
                <div className="rounded-control border border-status-success/25 bg-status-success-bg px-3 py-2">
                  <p className="text-[11px] uppercase tracking-wider text-status-success">Present</p>
                  <p className="font-display text-lg font-bold text-status-success">
                    {activeSession.present_count}
                  </p>
                </div>
                <div className="rounded-control border border-status-warning/25 bg-status-warning-bg px-3 py-2">
                  <p className="text-[11px] uppercase tracking-wider text-status-warning">Not Sure</p>
                  <p className="font-display text-lg font-bold text-status-warning">
                    {activeSession.not_sure_count}
                  </p>
                </div>
                <div className="rounded-control border border-border-subtle bg-surface-elevated/45 px-3 py-2">
                  <p className="text-[11px] uppercase tracking-wider text-ink-muted">
                    {activeSession.status === 'open' ? 'Pending' : 'Absent'}
                  </p>
                  <p className="font-display text-lg font-bold text-ink-primary">
                    {activeSession.status === 'open'
                      ? activeSession.pending_count
                      : activeSession.absent_count}
                  </p>
                </div>
              </div>

              {/* Classroom Photo Status / Extraction Notes */}
              {!activeSession.classroom_photo_uploaded ? (
                <div className="rounded-control border border-dashed border-border-strong bg-surface-elevated/35 p-4 text-xs text-ink-secondary flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <Upload className="h-4 w-4 text-brand-gold shrink-0" />
                    <span>
                      Upload or capture a clear classroom photograph to detect all student faces and
                      prepare attendance automatically.
                    </span>
                  </div>
                  <StatusBadge tone="warning">Awaiting Photo</StatusBadge>
                </div>
              ) : (
                <ClassroomDetectionViewer
                  sessionId={activeSession.id}
                  photoUploaded={activeSession.classroom_photo_uploaded}
                  photoUploadedAt={activeSession.classroom_photo_uploaded_at}
                  imageWidth={activeSession.classroom_image_width}
                  imageHeight={activeSession.classroom_image_height}
                  processingMs={activeSession.classroom_processing_ms}
                  detectedFaces={activeSession.detected_faces || []}
                  records={activeSession.records}
                  onReviewRecord={(rec) => {
                    setReviewingRecord(rec);
                    setReviewStatus(rec.final_status === 'absent' ? 'absent' : 'present');
                    setReviewReason(rec.correction_reason || '');
                  }}
                />
              )}

              {activeSession.classroom_extraction_notes && (
                <div className="rounded-control border border-status-warning/30 bg-status-warning-bg px-3.5 py-2.5 text-xs text-status-warning">
                  {activeSession.classroom_extraction_notes}
                </div>
              )}

              {/* Mobile Attendance Cards */}
              <div className="space-y-2.5 md:hidden">
                {activeSession.records.map((rec) => (
                  <article
                    key={rec.id}
                    className="rounded-control border border-border-subtle bg-surface-elevated/40 p-3.5 text-xs space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-ink-primary">{rec.student_name}</p>
                        <p className="font-mono text-[11px] text-ink-muted">
                          {rec.student_code}
                          {rec.batch ? ` • ${rec.batch}` : ''}
                        </p>
                      </div>
                      <StatusBadge tone={statusBadgeTone(rec.final_status)}>
                        {statusLabel(rec.final_status, activeSession.classroom_photo_uploaded)}
                      </StatusBadge>
                    </div>
                    <div className="grid grid-cols-2 gap-2 rounded bg-surface p-2 border border-border-subtle/70">
                      <div>
                        <p className="text-[10px] uppercase text-ink-muted">Enrollment</p>
                        <p className="font-medium text-ink-primary">{enrollmentLabel(rec)}</p>
                      </div>
                      <div>
                        <p className="text-[10px] uppercase text-ink-muted">Classroom Match</p>
                        <p className="capitalize font-medium text-ink-primary">
                          {rec.classroom_verification_status.replace('_', ' ')}
                        </p>
                      </div>
                    </div>
                    {rec.decision_notes && (
                      <p className="text-[11px] text-ink-muted">{rec.decision_notes}</p>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        setReviewingRecord(rec);
                        setReviewStatus(
                          rec.final_status === 'absent' ? 'absent' : 'present'
                        );
                        setReviewReason(rec.correction_reason || '');
                      }}
                      className="btn-secondary w-full py-2 text-xs"
                    >
                      Review / Edit
                    </button>
                  </article>
                ))}
              </div>

              {/* Desktop Attendance Roster Table */}
              <div className="hidden md:block overflow-x-auto rounded-control border border-border-subtle">
                <table className="min-w-full divide-y divide-border-subtle text-xs">
                  <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                    <tr>
                      <th className="px-3 py-2.5">Student</th>
                      <th className="px-3 py-2.5">Enrollment</th>
                      <th className="px-3 py-2.5">Classroom Match</th>
                      <th className="px-3 py-2.5">Final Status</th>
                      <th className="px-3 py-2.5 text-right">Manual Review</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle bg-surface">
                    {activeSession.records.map((rec) => (
                      <tr key={rec.id}>
                        <td className="px-3 py-2.5">
                          <p className="font-semibold text-ink-primary">{rec.student_name}</p>
                          <p className="font-mono text-[11px] text-ink-muted">
                            {rec.student_code}
                            {rec.batch ? ` • ${rec.batch}` : ''}
                          </p>
                        </td>

                        <td className="px-3 py-2.5">
                          <span className="font-medium text-ink-primary">
                            {enrollmentLabel(rec)}
                          </span>
                        </td>

                        <td className="px-3 py-2.5">
                          <span className="capitalize font-medium text-ink-primary">
                            {rec.classroom_verification_status.replace('_', ' ')}
                          </span>
                          {rec.calibrated_confidence_pct !== null &&
                            rec.calibrated_confidence_pct !== undefined && (
                              <p className="text-[11px] text-ink-secondary">
                                {rec.calibrated_confidence_pct.toFixed(1)}% calibrated
                              </p>
                            )}
                        </td>

                        <td className="px-3 py-2.5 space-y-1">
                          <StatusBadge tone={statusBadgeTone(rec.final_status)}>
                            {statusLabel(rec.final_status, activeSession.classroom_photo_uploaded)}
                          </StatusBadge>
                          {rec.decision_notes && (
                            <p className="text-[11px] text-ink-muted">{rec.decision_notes}</p>
                          )}
                          {rec.reviewed_by_name && (
                            <p className="text-[11px] text-ink-secondary">
                              Reviewed by {rec.reviewed_by_name}: {rec.correction_reason}
                            </p>
                          )}
                        </td>

                        <td className="px-3 py-2.5 text-right whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => {
                              setReviewingRecord(rec);
                              setReviewStatus(
                                rec.final_status === 'absent' ? 'absent' : 'present'
                              );
                              setReviewReason(rec.correction_reason || '');
                            }}
                            className="btn-secondary px-2.5 py-1 text-[11px]"
                          >
                            Review / Edit
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Manual Review Form Modal/Drawer */}
              {reviewingRecord && (
                <form
                  onSubmit={handleSubmitReview}
                  className="rounded-control border border-brand-gold/40 bg-brand-soft/45 p-4 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-ink-primary">
                      Manual Correction: {reviewingRecord.student_name} (
                      {reviewingRecord.student_code})
                    </h3>
                    <button
                      type="button"
                      onClick={() => setReviewingRecord(null)}
                      className="text-xs text-ink-muted hover:text-ink-primary"
                    >
                      Cancel
                    </button>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    <div>
                      <label htmlFor="att-review-decision" className="label-text">Decision</label>
                      <select
                        id="att-review-decision"
                        value={reviewStatus}
                        onChange={(e) =>
                          setReviewStatus(e.target.value as 'present' | 'absent')
                        }
                        className="select-control py-1.5 text-xs"
                      >
                        <option value="present">Present</option>
                        <option value="absent">Absent</option>
                      </select>
                    </div>
                    <div className="sm:col-span-2">
                      <label htmlFor="att-review-reason" className="label-text">Reason (Recorded in Audit Log) *</label>
                      <input
                        id="att-review-reason"
                        type="text"
                        required
                        minLength={3}
                        placeholder="e.g., Visually verified in row 2"
                        value={reviewReason}
                        onChange={(e) => setReviewReason(e.target.value)}
                        className="input-control py-1.5 text-xs"
                      />
                    </div>
                  </div>
                  <div className="flex justify-end gap-2">
                    <button
                      type="submit"
                      disabled={isSubmittingReview || reviewReason.trim().length < 3}
                      className="btn-primary px-4 py-1.5 text-xs"
                    >
                      {isSubmittingReview ? 'Saving...' : 'Save Manual Decision'}
                    </button>
                  </div>
                </form>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
};
