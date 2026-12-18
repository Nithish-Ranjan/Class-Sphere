import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bell,
  CalendarClock,
  ClipboardCheck,
  Clock,
  Siren,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { facultyPortalService } from '@/services/facultyPortalService';
import { FacultyDashboardResponse } from '@/types';

export const FacultyDashboardPage: React.FC = () => {
  const [data, setData] = useState<FacultyDashboardResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await facultyPortalService.getDashboard();
      setData(res);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load Faculty Dashboard.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  if (isLoading) return <LoadingState label="Loading today's faculty schedule..." />;
  if (error || !data) {
    return (
      <ErrorBanner
        message={error || 'Unable to load dashboard.'}
        onRetry={() => void loadDashboard()}
      />
    );
  }

  return (
    <div className="space-y-8">
      {/* Minimalistic Header */}
      <section className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
            {data.department_code} • {data.designation}
          </span>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Welcome, {data.teacher_name}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {data.today_day}, {data.today_date} • {data.assigned_subjects_count} active HOD
            subject assignment(s)
          </p>
        </div>

        <Link to="/faculty/timetable" className="btn-primary text-xs">
          <CalendarClock className="h-4 w-4" />
          View Full Timetable
        </Link>
      </section>

      {data.configuration_message && (
        <div className="flex items-start gap-2.5 rounded-card border border-status-warning/30 bg-status-warning-bg px-4 py-3.5 text-xs text-status-warning">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{data.configuration_message}</span>
        </div>
      )}

      {/* Next Scheduled Class + Focused KPI Summary Cards */}
      <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-4">
        <div className="card-surface p-5 space-y-2">
          <div className="flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Next Scheduled Class
            </span>
            <Clock className="h-4 w-4 text-brand-gold-hover" />
          </div>
          {data.next_scheduled_class ? (
            <>
              <p className="font-display text-lg font-bold text-ink-primary">
                {data.next_scheduled_class.subject_name}
              </p>
              <p className="text-xs text-ink-secondary">
                {data.next_scheduled_class.class_code} •{' '}
                {data.next_scheduled_class.section_name}
                {data.next_scheduled_class.batch
                  ? ` [${data.next_scheduled_class.batch}]`
                  : ''}
              </p>
              <p className="font-mono text-xs font-semibold text-brand-gold-hover">
                {data.next_scheduled_class.start_time} – {data.next_scheduled_class.end_time}
                {data.next_scheduled_class.room ? ` • ${data.next_scheduled_class.room}` : ''}
              </p>
            </>
          ) : (
            <p className="text-sm text-ink-secondary">No upcoming classes remaining today.</p>
          )}
        </div>

        <Link
          to="/faculty/attendance"
          className="card-surface p-5 space-y-2 hover:border-brand-gold/50 transition-colors"
        >
          <div className="flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Today&apos;s Attendance
            </span>
            <ClipboardCheck className="h-4 w-4 text-brand-gold-hover" />
          </div>
          <p className="font-display text-3xl font-bold text-ink-primary">
            {data.todays_attendance_summary.present_count}
          </p>
          <p className="text-xs text-ink-secondary">
            Present across {data.todays_attendance_summary.sessions_today} session(s) •{' '}
            {data.todays_attendance_summary.not_sure_count} manual review •{' '}
            {data.todays_attendance_summary.absent_count} absent
          </p>
        </Link>

        <Link
          to="/faculty/notifications"
          className="card-surface p-5 space-y-2 hover:border-brand-gold/50 transition-colors"
        >
          <div className="flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Important Notifications
            </span>
            <Bell className="h-4 w-4 text-brand-gold-hover" />
          </div>
          <p className="font-display text-3xl font-bold text-ink-primary">
            {data.important_notifications_count}
          </p>
          <p className="text-xs text-ink-secondary">Unread academic &amp; SOS alerts</p>
        </Link>

        <Link
          to="/faculty/sos"
          className="card-surface p-5 space-y-2 hover:border-status-danger/50 transition-colors"
        >
          <div className="flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Unresolved SOS Alerts
            </span>
            <Siren className="h-4 w-4 text-status-danger" />
          </div>
          <p className="font-display text-3xl font-bold text-ink-primary">
            {data.unresolved_sos_count}
          </p>
          <p className="text-xs text-ink-secondary">Active campus incidents requiring action</p>
        </Link>
      </section>

      {/* Today's Classes + Pending Attendance Sessions */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="card-surface p-6 space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between border-b border-border-subtle pb-3">
            <h2 className="font-display text-lg font-bold text-ink-primary">
              Today&apos;s Classes ({data.today_day})
            </h2>
            <StatusBadge tone="gold">{data.todays_classes.length} Scheduled</StatusBadge>
          </div>

          {data.todays_classes.length === 0 ? (
            <p className="text-sm text-ink-secondary py-4">
              You have no classes scheduled for {data.today_day} in published HOD timetables.
            </p>
          ) : (
            <ul className="divide-y divide-border-subtle">
              {data.todays_classes.map((slot) => (
                <li
                  key={slot.entry_id}
                  className="py-3 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <p className="font-semibold text-sm text-ink-primary">
                      {slot.subject_name}
                      {slot.subject_code ? ` (${slot.subject_code})` : ''}
                    </p>
                    <p className="text-xs text-ink-secondary">
                      {slot.class_name} • {slot.section_name}
                      {slot.batch ? ` • Batch ${slot.batch}` : ''}
                      {slot.room ? ` • Room ${slot.room}` : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-ink-primary">
                      {slot.start_time} – {slot.end_time}
                    </span>
                    <StatusBadge tone="neutral">{slot.activity_type}</StatusBadge>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card-surface p-6 space-y-4 lg:col-span-5">
          <div className="flex items-center justify-between border-b border-border-subtle pb-3">
            <h2 className="font-display text-lg font-bold text-ink-primary">
              Pending Attendance Sessions
            </h2>
            <StatusBadge
              tone={data.pending_attendance_sessions.length > 0 ? 'warning' : 'neutral'}
            >
              {data.pending_attendance_sessions.length} Pending
            </StatusBadge>
          </div>

          {data.pending_attendance_sessions.length === 0 ? (
            <p className="text-sm text-ink-secondary py-4">
              No open attendance windows or unreviewed sessions right now.
            </p>
          ) : (
            <ul className="space-y-2.5 text-xs">
              {data.pending_attendance_sessions.map((sess) => (
                <li
                  key={sess.session_id}
                  className="rounded-control border border-border-subtle bg-surface-elevated/45 p-3 flex items-center justify-between"
                >
                  <div>
                    <p className="font-semibold text-ink-primary">{sess.subject_name}</p>
                    <p className="text-ink-secondary">
                      {sess.class_name} • {sess.section_name}
                    </p>
                  </div>
                  <StatusBadge tone="warning">
                    {sess.status === 'open'
                      ? 'Window Open'
                      : `${sess.not_sure_count} Manual Review`}
                  </StatusBadge>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
};
