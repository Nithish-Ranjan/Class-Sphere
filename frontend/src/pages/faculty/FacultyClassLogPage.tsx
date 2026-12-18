import React, { useCallback, useEffect, useState } from 'react';
import {
  BookOpenText,
  CheckCircle2,
  Edit3,
  Loader2,
  Plus,
  RefreshCw,
} from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { facultyPortalService } from '@/services/facultyPortalService';
import {
  ClassLogEntry,
  ClassLogNote,
  FacultyAssignmentSummary,
} from '@/types';

function logStatusBadge(status: string): {
  label: string;
  tone: 'success' | 'warning' | 'info' | 'neutral';
} {
  if (status === 'completed') return { label: 'Completed', tone: 'success' };
  if (status === 'pending_review') return { label: 'Pending Review', tone: 'warning' };
  if (status === 'open') return { label: 'Session Open', tone: 'info' };
  return { label: 'Class Note', tone: 'neutral' };
}

export const FacultyClassLogPage: React.FC = () => {
  const [logs, setLogs] = useState<ClassLogEntry[]>([]);
  const [assignments, setAssignments] = useState<FacultyAssignmentSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Add/Edit Note state
  const [addingToSessionId, setAddingToSessionId] = useState<number | null>(null);
  const [standaloneAssignmentId, setStandaloneAssignmentId] = useState('');
  const [standaloneDate, setStandaloneDate] = useState(
    () => new Date().toISOString().slice(0, 10)
  );
  const [newNoteText, setNewNoteText] = useState('');
  const [editingNote, setEditingNote] = useState<ClassLogNote | null>(null);
  const [editNoteText, setEditNoteText] = useState('');
  const [isSaving, setIsSaving] = useState(false);

  const loadClassLog = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [logRes, assignRes] = await Promise.all([
        facultyPortalService.listClassLog({
          session_status: statusFilter || undefined,
        }),
        facultyPortalService.getAssignments(),
      ]);
      setLogs(logRes.items);
      setAssignments(assignRes);
      if (assignRes[0] && !standaloneAssignmentId) {
        setStandaloneAssignmentId(String(assignRes[0].assignment_id));
      }
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load Class Log records.'));
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter, standaloneAssignmentId]);

  useEffect(() => {
    void loadClassLog();
  }, [loadClassLog]);

  const handleSaveSessionNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addingToSessionId || newNoteText.trim().length < 2) return;
    setIsSaving(true);
    setFeedback(null);
    try {
      await facultyPortalService.createClassLogNote({
        attendance_session_id: addingToSessionId,
        note_text: newNoteText.trim(),
      });
      setAddingToSessionId(null);
      setNewNoteText('');
      setFeedback('Class note recorded with audit timestamp.');
      await loadClassLog();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to save class note.'));
    } finally {
      setIsSaving(false);
    }
  };

  const handleSaveStandaloneNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!standaloneAssignmentId || newNoteText.trim().length < 2) return;
    setIsSaving(true);
    setFeedback(null);
    try {
      await facultyPortalService.createClassLogNote({
        assignment_id: Number(standaloneAssignmentId),
        log_date: standaloneDate,
        note_text: newNoteText.trim(),
      });
      setNewNoteText('');
      setFeedback('Class note added to log.');
      await loadClassLog();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to create class log note.'));
    } finally {
      setIsSaving(false);
    }
  };

  const handleUpdateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingNote || editNoteText.trim().length < 2) return;
    setIsSaving(true);
    setFeedback(null);
    try {
      await facultyPortalService.updateClassLogNote(editingNote.id, editNoteText.trim());
      setEditingNote(null);
      setEditNoteText('');
      setFeedback('Class note updated.');
      await loadClassLog();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to update class note.'));
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) return <LoadingState label="Loading Class Log from attendance & timetable records..." />;
  if (error) return <ErrorBanner message={error} onRetry={() => void loadClassLog()} />;

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
            Live Timetable &amp; Attendance Audit Log
          </span>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">Class Log</h1>
          <p className="text-sm text-ink-secondary">
            Displays real conducted sessions from Attendance records and HOD timetable slots,
            along with audited faculty teaching notes.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter class log by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="select-control py-1.5 text-xs w-full sm:w-44"
          >
            <option value="">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="pending_review">Pending Review</option>
            <option value="open">Session Open</option>
            <option value="note_only">Class Note Only</option>
          </select>
          <button
            type="button"
            onClick={() => void loadClassLog()}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </section>

      {feedback && (
        <div className="flex items-center gap-2 rounded-control border border-status-success/30 bg-status-success-bg px-4 py-2.5 text-xs font-medium text-status-success">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      {/* Quick Add Standalone Class Note */}
      {assignments.length > 0 && addingToSessionId === null && !editingNote && (
        <form onSubmit={handleSaveStandaloneNote} className="card-surface p-5 space-y-3">
          <h2 className="font-display text-base font-bold text-ink-primary flex items-center gap-2">
            <Plus className="h-4 w-4 text-brand-gold-hover" />
            Log Faculty Teaching Note
          </h2>
          <div className="grid gap-3 md:grid-cols-4">
            <select
              value={standaloneAssignmentId}
              onChange={(e) => setStandaloneAssignmentId(e.target.value)}
              className="select-control py-1.5 text-xs md:col-span-2"
            >
              {assignments.map((a) => (
                <option key={a.assignment_id} value={a.assignment_id}>
                  {a.subject_name} — {a.class_code} ({a.section_name})
                </option>
              ))}
            </select>
            <input
              type="date"
              value={standaloneDate}
              onChange={(e) => setStandaloneDate(e.target.value)}
              className="input-control py-1.5 text-xs"
            />
            <button
              type="submit"
              disabled={isSaving || newNoteText.trim().length < 2}
              className="btn-primary py-1.5 text-xs"
            >
              {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Save Note'}
            </button>
          </div>
          <textarea
            rows={2}
            placeholder="Record topics covered, class milestones, or important events..."
            value={newNoteText}
            onChange={(e) => setNewNoteText(e.target.value)}
            className="input-control text-xs"
          />
        </form>
      )}

      {/* Class Log Entries */}
      {logs.length === 0 ? (
        <EmptyState
          icon={<BookOpenText className="h-6 w-6" />}
          title="No class log entries recorded yet"
          description="Conduct an attendance session or add a teaching note above to populate your verified Class Log."
        />
      ) : (
        <div className="space-y-4">
          {logs.map((item) => {
            const badge = logStatusBadge(item.session_status);
            return (
              <article key={item.log_key} className="card-surface p-5 space-y-3">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-display text-lg font-bold text-ink-primary">
                        {item.subject_name}
                        {item.subject_code ? ` (${item.subject_code})` : ''}
                      </h3>
                      <StatusBadge tone={badge.tone}>{badge.label}</StatusBadge>
                    </div>
                    <p className="text-xs text-ink-secondary mt-0.5">
                      {item.log_date} • {item.class_name} ({item.section_name})
                      {item.batch ? ` • Batch ${item.batch}` : ''} • {item.faculty_name}
                    </p>
                    {item.scheduled_info && (
                      <p className="text-[11px] text-ink-muted mt-0.5">
                        Scheduled: {item.scheduled_info}
                      </p>
                    )}
                  </div>

                  {item.attendance_session_id !== null && (
                    <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                      <StatusBadge tone="success">Present: {item.present_count}</StatusBadge>
                      <StatusBadge tone="danger">Absent: {item.absent_count}</StatusBadge>
                      <StatusBadge tone={item.manual_review_count > 0 ? 'warning' : 'neutral'}>
                        Manual Review: {item.manual_review_count}
                      </StatusBadge>
                    </div>
                  )}
                </div>

                {/* Notes List */}
                <div className="border-t border-border-subtle pt-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                      Faculty Notes ({item.notes.length})
                    </span>
                    {item.attendance_session_id !== null && (
                      <button
                        type="button"
                        onClick={() => {
                          setAddingToSessionId(item.attendance_session_id);
                          setEditingNote(null);
                          setNewNoteText('');
                        }}
                        className="btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        <Plus className="h-3 w-3" />
                        Add Session Note
                      </button>
                    )}
                  </div>

                  {item.notes.map((n) => (
                    <div
                      key={n.id}
                      className="rounded-control border border-border-subtle bg-surface-elevated/45 p-3 text-xs space-y-1"
                    >
                      {editingNote?.id === n.id ? (
                        <form onSubmit={handleUpdateNote} className="space-y-2">
                          <textarea
                            rows={2}
                            value={editNoteText}
                            onChange={(e) => setEditNoteText(e.target.value)}
                            className="input-control text-xs"
                          />
                          <div className="flex gap-2">
                            <button type="submit" disabled={isSaving} className="btn-primary px-3 py-1 text-xs">
                              Save Changes
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingNote(null)}
                              className="btn-ghost px-2.5 py-1 text-xs"
                            >
                              Cancel
                            </button>
                          </div>
                        </form>
                      ) : (
                        <>
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-ink-primary whitespace-pre-wrap">{n.note_text}</p>
                            <button
                              type="button"
                              aria-label="Edit class note"
                              onClick={() => {
                                setEditingNote(n);
                                setEditNoteText(n.note_text);
                                setAddingToSessionId(null);
                              }}
                              className="rounded-md p-1.5 text-ink-muted hover:bg-surface hover:text-ink-primary shrink-0"
                              title="Edit note"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                          <p className="text-[11px] text-ink-muted">
                            Created by {n.created_by_name} ({new Date(n.created_at).toLocaleString()})
                            {n.updated_at !== n.created_at
                              ? ` • Modified by ${n.updated_by_name} (${new Date(n.updated_at).toLocaleString()})`
                              : ''}
                          </p>
                        </>
                      )}
                    </div>
                  ))}

                  {addingToSessionId === item.attendance_session_id &&
                    item.attendance_session_id !== null && (
                      <form onSubmit={handleSaveSessionNote} className="space-y-2 pt-1">
                        <textarea
                          rows={2}
                          required
                          placeholder="Add teaching note or event for this session..."
                          value={newNoteText}
                          onChange={(e) => setNewNoteText(e.target.value)}
                          className="input-control text-xs"
                        />
                        <div className="flex gap-2">
                          <button type="submit" disabled={isSaving} className="btn-primary px-3 py-1 text-xs">
                            Save Note
                          </button>
                          <button
                            type="button"
                            onClick={() => setAddingToSessionId(null)}
                            className="btn-ghost px-2.5 py-1 text-xs"
                          >
                            Cancel
                          </button>
                        </div>
                      </form>
                    )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
