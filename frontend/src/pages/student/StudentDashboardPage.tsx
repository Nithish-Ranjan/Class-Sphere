import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  CalendarClock,
  ClipboardCheck,
  GraduationCap,
  ShieldCheck,
} from 'lucide-react';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { studentService } from '@/services/studentService';
import { StudentDashboardResponse } from '@/types';
import { formatAcademicYear, formatClassSection } from '@/utils/formatters';

export const StudentDashboardPage: React.FC = () => {
  const [data, setData] = useState<StudentDashboardResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await studentService.getDashboard();
      setData(res);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to load student dashboard.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  if (isLoading) {
    return <LoadingState label="Loading your student overview..." />;
  }

  if (error || !data) {
    return <ErrorBanner message={error || 'Dashboard unavailable.'} onRetry={() => void loadDashboard()} />;
  }

  const { profile, attendance_summary, todays_timetable, recent_notifications, activity_highlights } =
    data;
  const completedCount =
    attendance_summary.present_count +
    attendance_summary.not_sure_count +
    attendance_summary.absent_count;
  const presentPct =
    completedCount > 0 ? Math.round((attendance_summary.present_count / completedCount) * 100) : null;

  return (
    <div className="space-y-6">
      {/* 1. Student Profile Summary */}
      <section className="card-surface p-5 sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
              Student Overview
            </span>
            <h1 className="font-display text-2xl font-bold text-ink-primary">
              {profile.full_name}
            </h1>
            <p className="text-xs text-ink-secondary">
              <span className="font-mono font-semibold text-ink-primary">
                {profile.student_code}
              </span>{' '}
              • {profile.department_name} • AY {formatAcademicYear(profile.academic_year_label)} •{' '}
              {profile.class_code && profile.section_name
                ? formatClassSection(profile.class_code, profile.section_name)
                : 'Class Unassigned'}
              {profile.batch ? ` • Batch ${profile.batch}` : ''}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {profile.face_enrollment_status === 'enrolled' ? (
              <StatusBadge tone="success">
                <ShieldCheck className="h-3.5 w-3.5" />
                Face Enrolled
              </StatusBadge>
            ) : profile.manual_attendance_only ? (
              <StatusBadge tone="info">Manual Attendance</StatusBadge>
            ) : (
              <Link
                to="/student/enrollment"
                className="btn-primary px-3.5 py-2 text-xs"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Complete Face Enrollment
              </Link>
            )}
          </div>
        </div>
      </section>

      {/* Main Minimalistic Grid */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* 2. Today's Timetable */}
        <section className="card-surface p-5 space-y-3">
          <div className="flex items-center justify-between gap-2 border-b border-border-subtle pb-2.5">
            <div className="flex items-center gap-2">
              <CalendarClock className="h-4 w-4 text-brand-gold-hover" />
              <h2 className="font-display text-base font-bold text-ink-primary">
                Today&apos;s Timetable ({data.today_day})
              </h2>
            </div>
            <span className="text-[11px] font-medium text-ink-muted">{data.today_date}</span>
          </div>

          {todays_timetable.length === 0 ? (
            <p className="py-4 text-xs text-ink-muted">
              No scheduled classes published for today.
            </p>
          ) : (
            <ul className="divide-y divide-border-subtle">
              {todays_timetable.map((slot) => (
                <li
                  key={slot.entry_id}
                  className="flex items-center justify-between gap-3 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-ink-primary">
                      {slot.subject_name}
                      {slot.subject_code ? ` (${slot.subject_code})` : ''}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      {slot.teacher_name}
                      {slot.room ? ` • Room ${slot.room}` : ''}
                      {slot.batch ? ` • Batch ${slot.batch}` : ''}
                    </p>
                  </div>
                  <span className="shrink-0 rounded-control bg-surface-elevated px-2.5 py-1 font-mono text-[11px] font-semibold text-brand-gold-hover">
                    {slot.start_time} – {slot.end_time}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* 3. Attendance Summary */}
        <section className="card-surface p-5 space-y-3">
          <div className="flex items-center justify-between gap-2 border-b border-border-subtle pb-2.5">
            <div className="flex items-center gap-2">
              <ClipboardCheck className="h-4 w-4 text-brand-gold-hover" />
              <h2 className="font-display text-base font-bold text-ink-primary">
                Attendance Summary
              </h2>
            </div>
            <Link
              to="/student/attendance"
              className="text-xs font-semibold text-brand-gold-hover hover:underline"
            >
              View Sessions
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-center">
            <div className="rounded-control bg-surface-elevated/70 p-3">
              <p className="text-lg font-bold text-ink-primary">
                {attendance_summary.total_sessions}
              </p>
              <p className="text-[11px] text-ink-muted">Sessions</p>
            </div>
            <div className="rounded-control bg-status-success-bg p-3">
              <p className="text-lg font-bold text-status-success">
                {attendance_summary.present_count}
              </p>
              <p className="text-[11px] text-ink-secondary">Present</p>
            </div>
            <div className="rounded-control bg-status-warning-bg p-3">
              <p className="text-lg font-bold text-status-warning">
                {attendance_summary.not_sure_count}
              </p>
              <p className="text-[11px] text-ink-secondary">Not Sure</p>
            </div>
            <div className="rounded-control bg-status-danger-bg p-3">
              <p className="text-lg font-bold text-status-danger">
                {attendance_summary.absent_count}
              </p>
              <p className="text-[11px] text-ink-secondary">Absent</p>
            </div>
          </div>

          <p className="text-xs text-ink-secondary">
            {presentPct !== null
              ? `Verified presence rate across closed/recorded sessions: ${presentPct}%.`
              : 'Your verified attendance rate will appear after faculty sessions conclude.'}
          </p>
        </section>

        {/* 4. Recent Notifications */}
        <section className="card-surface p-5 space-y-3">
          <div className="flex items-center justify-between gap-2 border-b border-border-subtle pb-2.5">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-brand-gold-hover" />
              <h2 className="font-display text-base font-bold text-ink-primary">
                Recent Notifications
              </h2>
            </div>
            <Link
              to="/student/notifications"
              className="text-xs font-semibold text-brand-gold-hover hover:underline"
            >
              Open Inbox
            </Link>
          </div>

          {recent_notifications.length === 0 ? (
            <p className="py-4 text-xs text-ink-muted">No recent notifications.</p>
          ) : (
            <ul className="space-y-2.5">
              {recent_notifications.map((note) => (
                <li
                  key={note.id}
                  className="rounded-control border border-border-subtle bg-surface-elevated/40 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold text-ink-primary">{note.title}</p>
                    {!note.is_read && <StatusBadge tone="info">New</StatusBadge>}
                  </div>
                  <p className="mt-1 text-[11px] text-ink-secondary line-clamp-2">
                    {note.message}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* 5. Important Activity Highlights */}
        <section className="card-surface p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-2.5">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-brand-gold-hover" />
              <h2 className="font-display text-base font-bold text-ink-primary">
                Activity Highlights
              </h2>
              <StatusBadge tone="warning">DEMO DATA</StatusBadge>
            </div>
            <div className="flex items-center gap-3 text-xs font-semibold">
              <Link to="/student/activity" className="text-brand-gold-hover hover:underline">
                Details
              </Link>
              <Link
                to="/student/activity-comparison"
                className="inline-flex items-center gap-1 text-brand-gold-hover hover:underline"
              >
                <BarChart3 className="h-3.5 w-3.5" />
                Compare
              </Link>
            </div>
          </div>

          <p className="text-[11px] text-ink-muted">
            Simulated demonstration activity summaries only — separate from real attendance and
            biometric data.
          </p>

          {activity_highlights.latest_items.length === 0 ? (
            <div className="rounded-control border border-border-subtle bg-surface-elevated/40 p-4 text-xs text-ink-secondary flex items-center justify-between gap-3">
              <span>No demo activity records loaded yet.</span>
              <Link to="/student/activity" className="btn-secondary px-3 py-1.5 text-xs">
                Open Student Activity
              </Link>
            </div>
          ) : (
            <ul className="space-y-2">
              {activity_highlights.latest_items.map((item) => (
                <li
                  key={item.id}
                  className="flex items-start justify-between gap-3 rounded-control border border-border-subtle bg-surface-elevated/40 p-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-ink-primary">
                        {item.activity_category}
                      </span>
                      <span className="text-[11px] text-ink-muted">{item.subject_name}</span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-ink-secondary">
                      {item.activity_summary}
                    </p>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-ink-muted">
                    {new Date(item.recorded_at).toLocaleDateString()}
                  </span>
                </li>
              ))}
            </ul>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px] text-ink-muted">
            <GraduationCap className="h-3.5 w-3.5" />
            <span>
              Total highlights: {activity_highlights.total_records} record(s) across{' '}
              {Object.keys(activity_highlights.category_counts).length} categories.
            </span>
          </div>
        </section>
      </div>
    </div>
  );
};
