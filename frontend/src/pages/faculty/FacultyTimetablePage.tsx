import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, BookOpen, CalendarClock } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { facultyPortalService } from '@/services/facultyPortalService';
import { FacultyTimetableResponse } from '@/types';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export const FacultyTimetablePage: React.FC = () => {
  const [data, setData] = useState<FacultyTimetableResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTimetable = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await facultyPortalService.getTimetable();
      setData(res);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load your published timetable.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTimetable();
  }, [loadTimetable]);

  if (isLoading) return <LoadingState label="Loading HOD-assigned timetable..." />;
  if (error || !data) {
    return (
      <ErrorBanner
        message={error || 'Unable to load timetable.'}
        onRetry={() => void loadTimetable()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
            HOD-Published Teaching Schedule
          </span>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            My Timetable &amp; Subject Assignments
          </h1>
          <p className="text-sm text-ink-secondary">
            Showing only verified classes assigned to {data.teacher_name} ({data.teacher_code})
            in {data.department_name}.
          </p>
        </div>
        <StatusBadge tone="gold">{data.slots.length} Published Slot(s)</StatusBadge>
      </section>

      {data.configuration_message && (
        <div className="flex items-start gap-2.5 rounded-card border border-status-warning/30 bg-status-warning-bg px-4 py-3.5 text-xs text-status-warning">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{data.configuration_message}</span>
        </div>
      )}

      {/* Published Weekly Timetable */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center gap-2 border-b border-border-subtle pb-3">
          <CalendarClock className="h-5 w-5 text-brand-gold-hover" />
          <h2 className="font-display text-lg font-bold text-ink-primary">
            Weekly Assigned Schedule
          </h2>
        </div>

        {data.slots.length === 0 ? (
          <EmptyState
            icon={<CalendarClock className="h-6 w-6" />}
            title="No published timetable slots for your account"
            description="Once your HOD publishes a verified timetable assigning periods to you, those classes appear here automatically."
          />
        ) : (
          <div className="space-y-4">
            {DAYS.map((day) => {
              const daySlots = data.slots.filter((s) => s.day_of_week === day);
              if (daySlots.length === 0) return null;
              return (
                <div
                  key={day}
                  className="rounded-control border border-border-subtle bg-surface-elevated/45 p-4 space-y-2.5"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold text-ink-primary">{day}</h3>
                    {daySlots[0]?.is_today && <StatusBadge tone="success">Today</StatusBadge>}
                  </div>
                  <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                    {daySlots.map((slot) => (
                      <div
                        key={slot.entry_id}
                        className="rounded-control border border-border-subtle bg-surface p-3 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-brand-gold-hover">
                            {slot.start_time}–{slot.end_time}
                            {slot.period_range ? ` (P${slot.period_range})` : ''}
                          </span>
                          <StatusBadge tone="neutral">{slot.activity_type}</StatusBadge>
                        </div>
                        <p className="font-semibold text-sm text-ink-primary">
                          {slot.subject_name}
                          {slot.subject_code ? ` (${slot.subject_code})` : ''}
                        </p>
                        <p className="text-ink-secondary">
                          Class {slot.class_code || slot.class_name} -{' '}
                          {slot.section_name.startsWith('Section') ? slot.section_name : `Section ${slot.section_name}`}
                          {slot.batch ? ` • Batch ${slot.batch}` : ''}
                        </p>
                        <p className="text-ink-muted">
                          AY {slot.academic_year_label.replace(/-/g, '–')}
                          {slot.room ? ` • Room ${slot.room}` : ''}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Official HOD Assignments */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center gap-2 border-b border-border-subtle pb-3">
          <BookOpen className="h-5 w-5 text-brand-gold-hover" />
          <h2 className="font-display text-lg font-bold text-ink-primary">
            Official HOD Class &amp; Subject Assignments ({data.assignments.length})
          </h2>
        </div>

        {data.assignments.length === 0 ? (
          <p className="text-sm text-ink-secondary">
            No active HOD subject assignments found for your profile.
          </p>
        ) : (
          <>
            <div className="space-y-2.5 sm:hidden">
              {data.assignments.map((a) => (
                <div
                  key={a.assignment_id}
                  className="rounded-control border border-border-subtle bg-surface-elevated/40 p-3 text-xs space-y-1"
                >
                  <p className="font-semibold text-ink-primary">
                    {a.subject_name}
                    {a.subject_code ? ` (${a.subject_code})` : ''}
                  </p>
                  <p className="text-ink-secondary">
                    Class {a.class_code} -{' '}
                    {a.section_name.startsWith('Section') ? a.section_name : `Section ${a.section_name}`}
                  </p>
                  <div className="flex items-center justify-between text-[11px] text-ink-muted pt-1">
                    <span>AY {a.academic_year_label.replace(/-/g, '–')}</span>
                    <span className="font-mono font-semibold text-ink-primary">
                      {a.student_count} students
                    </span>
                  </div>
                </div>
              ))}
            </div>

            <div className="hidden sm:block overflow-x-auto rounded-control border border-border-subtle">
            <table className="min-w-full divide-y divide-border-subtle text-xs">
              <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                <tr>
                  <th className="px-3 py-2.5">Subject</th>
                  <th className="px-3 py-2.5">Class &amp; Section</th>
                  <th className="px-3 py-2.5">Academic Year</th>
                  <th className="px-3 py-2.5 text-right">Enrolled Students</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle bg-surface">
                {data.assignments.map((a) => (
                  <tr key={a.assignment_id}>
                    <td className="px-3 py-2.5 font-semibold text-ink-primary">
                      {a.subject_name}
                      {a.subject_code ? ` (${a.subject_code})` : ''}
                    </td>
                    <td className="px-3 py-2.5 text-ink-secondary">
                      Class {a.class_code} -{' '}
                      {a.section_name.startsWith('Section') ? a.section_name : `Section ${a.section_name}`}
                    </td>
                    <td className="px-3 py-2.5 text-ink-secondary">
                      AY {a.academic_year_label.replace(/-/g, '–')}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-semibold text-ink-primary">
                      {a.student_count}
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
  );
};
