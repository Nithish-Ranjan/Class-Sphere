import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  ClipboardCheck,
  Info,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { attendanceService } from '@/services/attendanceService';
import { studentService } from '@/services/studentService';
import { StudentAttendanceSession, StudentProfile } from '@/types';
import { formatClassSection } from '@/utils/formatters';

export const StudentAttendancePage: React.FC = () => {
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [sessions, setSessions] = useState<StudentAttendanceSession[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const [profileData, sessionsData] = await Promise.all([
        studentService.getMyProfile(),
        attendanceService.listStudentSessions(),
      ]);
      setProfile(profileData);
      setSessions(sessionsData);
    } catch (err) {
      setLoadError(extractApiErrorMessage(err, 'Failed to load attendance sessions.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  if (isLoading) return <LoadingState label="Loading your class attendance sessions..." />;
  if (loadError) return <ErrorBanner message={loadError} onRetry={() => void loadWorkspace()} />;

  const isEnrolled = profile?.face_enrollment_status === 'enrolled';
  const isManualOnly = Boolean(profile?.manual_attendance_only);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-highlight">
            Classroom-Verified Student Attendance
          </span>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Active &amp; Recent Attendance Sessions
          </h1>
          <p className="text-sm text-ink-secondary">
            Attendance is prepared automatically from your instructor&apos;s classroom photograph
            using your one-time registered reference face. No daily selfie submission is needed.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadWorkspace()}
          className="btn-secondary text-xs self-start"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {/* Enrollment Status Notice */}
      {isEnrolled ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-status-success/30 bg-status-success-bg px-4 py-3.5 text-xs text-status-success">
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">
                Reference Face Enrolled — No Per-Session Selfies Required
              </p>
              <p className="text-ink-secondary">
                Your stored reference embedding is matched automatically when your faculty uploads
                the classroom photograph.
              </p>
            </div>
          </div>
          <Link to="/student/enrollment" className="btn-secondary px-3 py-1.5 text-xs shrink-0">
            <ShieldCheck className="h-3.5 w-3.5" />
            Manage Enrollment
          </Link>
        </div>
      ) : isManualOnly ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-status-info/30 bg-status-info-bg px-4 py-3.5 text-xs text-status-info">
          <div className="flex items-start gap-2.5">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">Manual Attendance Alternative Active</p>
              <p className="text-ink-secondary">
                Your instructor confirms your attendance manually during each class session.
              </p>
            </div>
          </div>
          <Link to="/student/enrollment" className="btn-secondary px-3 py-1.5 text-xs shrink-0">
            Enrollment Preferences
          </Link>
        </div>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-status-warning/35 bg-status-warning-bg px-4 py-3.5 text-xs text-status-warning">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">Initial Reference Face Enrollment Pending</p>
              <p className="text-ink-secondary">
                Complete your one-time face enrollment (or select the manual attendance alternative)
                so automated classroom verification can recognize you.
              </p>
            </div>
          </div>
          <Link to="/student/enrollment" className="btn-primary px-3.5 py-2 text-xs shrink-0">
            Complete Face Enrollment
          </Link>
        </div>
      )}

      {sessions.length === 0 ? (
        <EmptyState
          icon={<ClipboardCheck className="h-6 w-6" />}
          title="No attendance sessions for your section yet"
          description="When your instructor starts an attendance session and captures the classroom photograph, your verified attendance status will appear here."
        />
      ) : (
        <div className="space-y-4">
          {sessions.map((s) => {
            const rec = s.my_record;
            const statusText = rec
              ? rec.final_status === 'pending' && s.classroom_photo_uploaded
                ? 'PENDING ABSENCE'
                : rec.final_status.replace('_', ' ').toUpperCase()
              : 'PENDING';

            return (
              <article key={s.session_id} className="card-surface p-5 space-y-2.5">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-display text-lg font-bold text-ink-primary">
                        {s.subject_name}
                        {s.subject_code ? ` (${s.subject_code})` : ''}
                      </h2>
                      <StatusBadge tone={s.status === 'open' ? 'success' : 'neutral'}>
                        {s.status === 'open' ? 'WINDOW OPEN' : 'CLOSED'}
                      </StatusBadge>
                      <StatusBadge tone={s.classroom_photo_uploaded ? 'info' : 'neutral'}>
                        {s.classroom_photo_uploaded
                          ? 'Classroom Photo Processed'
                          : 'Awaiting Classroom Photo'}
                      </StatusBadge>
                    </div>
                    <p className="text-xs text-ink-secondary mt-0.5">
                      {s.faculty_name} • {formatClassSection(s.class_name, s.section_name)}
                      {s.batch ? ` • Batch ${s.batch}` : ''} • {s.session_date}
                    </p>
                  </div>

                  {rec && (
                    <StatusBadge
                      tone={
                        rec.final_status === 'present'
                          ? 'success'
                          : rec.final_status === 'not_sure'
                            ? 'warning'
                            : rec.final_status === 'absent'
                              ? 'danger'
                              : 'neutral'
                      }
                    >
                      Status: {statusText}
                    </StatusBadge>
                  )}
                </div>

                {rec?.decision_notes && (
                  <p className="text-xs text-ink-secondary">{rec.decision_notes}</p>
                )}

                {rec?.reviewed_by_name && (
                  <p className="text-xs text-ink-muted">
                    Manually reviewed by {rec.reviewed_by_name}
                    {rec.correction_reason ? `: ${rec.correction_reason}` : ''}
                  </p>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
