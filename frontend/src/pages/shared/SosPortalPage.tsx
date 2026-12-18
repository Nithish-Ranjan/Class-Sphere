import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  ShieldCheck,
  Siren,
  Trash2,
  UserPlus,
} from 'lucide-react';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { useAuth } from '@/hooks/useAuth';
import { extractApiErrorMessage } from '@/services/api';
import { notificationsSosService } from '@/services/notificationsSosService';
import {
  EmergencyContact,
  EmergencyContactCandidate,
  SosIncident,
  SosListResponse,
} from '@/types';

const EMERGENCY_CATEGORIES = [
  'Medical Emergency',
  'Safety / Security Concern',
  'Lab / Equipment Hazard',
  'Classroom Disturbance',
  'Urgent Assistance Required',
];

function sosStatusTone(status: string): 'danger' | 'info' | 'success' {
  if (status === 'resolved') return 'success';
  if (status === 'acknowledged') return 'info';
  return 'danger';
}

export const SosPortalPage: React.FC = () => {
  const { user } = useAuth();
  const role = user?.role;

  const [sosData, setSosData] = useState<SosListResponse | null>(null);
  const [contacts, setContacts] = useState<EmergencyContact[]>([]);
  const [candidates, setCandidates] = useState<EmergencyContactCandidate[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Submission state (Student & Faculty)
  const [category, setCategory] = useState(EMERGENCY_CATEGORIES[0]);
  const [description, setDescription] = useState('');
  const [confirmSendOpen, setConfirmSendOpen] = useState(false);
  const [isSending, setIsSending] = useState(false);

  // Resolution state (HOD & Faculty)
  const [resolvingIncident, setResolvingIncident] = useState<SosIncident | null>(null);
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [isUpdatingIncident, setIsUpdatingIncident] = useState(false);

  // HOD Emergency Contact form
  const [newContactUserId, setNewContactUserId] = useState('');
  const [newContactRoleLabel, setNewContactRoleLabel] = useState('');
  const [isAddingContact, setIsAddingContact] = useState(false);

  const loadAll = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [sosRes, ecRes, candRes] = await Promise.all([
        notificationsSosService.listSos(),
        notificationsSosService.listEmergencyContacts(),
        role === 'hod'
          ? notificationsSosService.listEmergencyContactCandidates()
          : Promise.resolve([]),
      ]);
      setSosData(sosRes);
      setContacts(ecRes);
      setCandidates(candRes);
      if (candRes[0] && !newContactUserId) {
        setNewContactUserId(String(candRes[0].user_id));
      }
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load SOS incidents.'));
    } finally {
      setIsLoading(false);
    }
  }, [role, newContactUserId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleConfirmSendSos = async () => {
    setIsSending(true);
    setError(null);
    setFeedback(null);
    try {
      const payload = {
        emergency_category: category,
        description: description.trim() || undefined,
      };
      const created =
        role === 'student'
          ? await notificationsSosService.submitStudentSos(payload)
          : await notificationsSosService.submitFacultySos(payload);
      setConfirmSendOpen(false);
      setDescription('');
      setFeedback(
        `SOS incident #${created.id} submitted (${created.emergency_category}). In-app notifications were persisted for ${created.recipient_count} authorised recipient(s).`
      );
      await loadAll();
    } catch (err) {
      setConfirmSendOpen(false);
      setError(extractApiErrorMessage(err, 'Unable to submit SOS alert.'));
    } finally {
      setIsSending(false);
    }
  };

  const handleAcknowledge = async (incidentId: number) => {
    setIsUpdatingIncident(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await notificationsSosService.acknowledgeSos(incidentId);
      setFeedback(`Acknowledged SOS incident #${updated.id}. Sender has been notified in-app.`);
      await loadAll();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to acknowledge incident.'));
    } finally {
      setIsUpdatingIncident(false);
    }
  };

  const handleResolveSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resolvingIncident || resolutionNotes.trim().length < 3) return;
    setIsUpdatingIncident(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await notificationsSosService.resolveSos(
        resolvingIncident.id,
        resolutionNotes.trim()
      );
      setResolvingIncident(null);
      setResolutionNotes('');
      setFeedback(`Resolved SOS incident #${updated.id}. Audit trail recorded.`);
      await loadAll();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to resolve incident.'));
    } finally {
      setIsUpdatingIncident(false);
    }
  };

  const handleAddEmergencyContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newContactUserId || newContactRoleLabel.trim().length < 2) return;
    setIsAddingContact(true);
    setError(null);
    setFeedback(null);
    try {
      const created = await notificationsSosService.addEmergencyContact({
        user_id: Number(newContactUserId),
        role_label: newContactRoleLabel.trim(),
      });
      setNewContactRoleLabel('');
      setFeedback(`Added ${created.full_name} (${created.role_label}) as an authorised emergency contact.`);
      await loadAll();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to add emergency contact.'));
    } finally {
      setIsAddingContact(false);
    }
  };

  const handleDeleteContact = async (contactId: number) => {
    setError(null);
    try {
      await notificationsSosService.deleteEmergencyContact(contactId);
      await loadAll();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to remove emergency contact.'));
    }
  };

  if (isLoading) return <LoadingState label="Loading SOS incident management..." />;
  if (error && !sosData) return <ErrorBanner message={error} onRetry={() => void loadAll()} />;

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-status-danger">
          In-App Emergency Dispatch &amp; Incident Tracking
        </span>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
          {role === 'hod'
            ? 'SOS Incident Management & Emergency Contacts'
            : role === 'teacher'
              ? 'Faculty SOS & Student Incident Response'
              : 'Student Emergency SOS'}
        </h1>
        <p className="text-sm text-ink-secondary">
          All SOS alerts are persisted in PostgreSQL and delivered exclusively through Class
          Sphere&apos;s website Notifications center to authorised recipients.
        </p>
      </section>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-control border border-status-danger/35 bg-status-danger-bg px-4 py-3 text-xs text-status-danger"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {feedback && (
        <div className="flex items-start gap-2 rounded-control border border-status-success/35 bg-status-success-bg px-4 py-3 text-xs text-status-success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      {/* SOS Submission Card (Student & Faculty) */}
      {(role === 'student' || role === 'teacher') && (
        <section className="card-surface p-6 space-y-4 border-status-danger/25">
          <div className="flex items-center gap-2">
            <Siren className="h-5 w-5 text-status-danger" />
            <h2 className="font-display text-lg font-bold text-ink-primary">
              {role === 'student' ? 'Send Student SOS Alert' : 'Send Faculty SOS Alert'}
            </h2>
          </div>
          <p className="text-xs text-ink-secondary">
            {role === 'student'
              ? 'Notifies your assigned section faculty, Head of Department (HOD), and configured departmental emergency recipients inside Class Sphere.'
              : 'Notifies your Head of Department (HOD) and configured departmental emergency recipients inside Class Sphere.'}
          </p>

          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <label htmlFor="sos-category" className="label-text">
                Emergency Category *
              </label>
              <select
                id="sos-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="select-control"
              >
                {EMERGENCY_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-2">
              <label htmlFor="sos-desc" className="label-text">
                Location / Short Description (Optional)
              </label>
              <input
                id="sos-desc"
                type="text"
                maxLength={1000}
                placeholder="e.g., Room LH-6 / Lab 2 — brief details..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="input-control"
              />
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setConfirmSendOpen(true)}
              className="btn-accent px-5 py-2.5 text-sm font-semibold"
            >
              <Siren className="h-4 w-4" />
              Trigger SOS Alert
            </button>
          </div>
        </section>
      )}

      {/* Incident List & Management */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-3">
          <h2 className="font-display text-lg font-bold text-ink-primary">
            {role === 'student'
              ? `My Submitted SOS Incidents (${sosData?.total || 0})`
              : `SOS Incident Queue & History (${sosData?.total || 0})`}
          </h2>
          {role !== 'student' && (
            <StatusBadge tone={(sosData?.unresolved_count || 0) > 0 ? 'danger' : 'success'}>
              {sosData?.unresolved_count || 0} Unresolved Assigned
            </StatusBadge>
          )}
        </div>

        {!sosData || sosData.items.length === 0 ? (
          <EmptyState
            icon={<ShieldCheck className="h-6 w-6" />}
            title="No SOS incidents recorded"
            description="Submitted emergency incidents and their acknowledgement/resolution history will appear here."
          />
        ) : (
          <div className="space-y-3">
            {sosData.items.map((inc) => (
              <article
                key={inc.id}
                className="rounded-control border border-border-subtle bg-surface-elevated/40 p-4 space-y-2.5 text-xs"
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-ink-primary">#{inc.id}</span>
                    <StatusBadge tone={sosStatusTone(inc.status)}>
                      {inc.status.toUpperCase()}
                    </StatusBadge>
                    <StatusBadge tone="neutral">{inc.sender_role.toUpperCase()}</StatusBadge>
                    <span className="font-bold text-sm text-ink-primary">
                      {inc.emergency_category}
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-ink-muted">
                    {new Date(inc.created_at).toLocaleString()}
                  </span>
                </div>

                <p className="text-ink-secondary">
                  <strong>Sender:</strong> {inc.sender_name}
                  {inc.student_code ? ` (${inc.student_code})` : ''}
                  {inc.teacher_code ? ` (${inc.teacher_code})` : ''}
                  {inc.class_name ? ` • ${inc.class_name} (${inc.section_name})` : ''}
                  {inc.assigned_faculty_name ? ` • Assigned: ${inc.assigned_faculty_name}` : ''}
                  {' • '}Delivered to {inc.recipient_count} recipient(s)
                </p>

                {inc.description && (
                  <p className="rounded bg-surface px-3 py-2 text-ink-primary border border-border-subtle">
                    {inc.description}
                  </p>
                )}

                {inc.acknowledged_by_name && (
                  <p className="text-status-info">
                    Acknowledged by {inc.acknowledged_by_name} at{' '}
                    {inc.acknowledged_at ? new Date(inc.acknowledged_at).toLocaleString() : '—'}
                  </p>
                )}

                {inc.resolved_by_name && (
                  <p className="text-status-success">
                    Resolved by {inc.resolved_by_name} at{' '}
                    {inc.resolved_at ? new Date(inc.resolved_at).toLocaleString() : '—'} —{' '}
                    {inc.resolution_details}
                  </p>
                )}

                {inc.can_manage && inc.status !== 'resolved' && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {inc.status === 'open' && (
                      <button
                        type="button"
                        disabled={isUpdatingIncident}
                        onClick={() => void handleAcknowledge(inc.id)}
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        Acknowledge
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={isUpdatingIncident}
                      onClick={() => {
                        setResolvingIncident(inc);
                        setResolutionNotes('');
                      }}
                      className="btn-primary px-3 py-1.5 text-xs"
                    >
                      Resolve Incident
                    </button>
                  </div>
                )}

                {resolvingIncident?.id === inc.id && (
                  <form onSubmit={handleResolveSubmit} className="pt-2 space-y-2 border-t border-border-subtle">
                    <label htmlFor={`sos-res-${inc.id}`} className="label-text">Resolution Notes *</label>
                    <textarea
                      id={`sos-res-${inc.id}`}
                      rows={2}
                      required
                      minLength={3}
                      placeholder="Describe action taken to resolve this incident..."
                      value={resolutionNotes}
                      onChange={(e) => setResolutionNotes(e.target.value)}
                      className="input-control text-xs"
                    />
                    <div className="flex gap-2">
                      <button type="submit" disabled={isUpdatingIncident} className="btn-primary px-3 py-1.5 text-xs">
                        {isUpdatingIncident ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Confirm Resolution'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setResolvingIncident(null)}
                        className="btn-ghost px-2.5 py-1.5 text-xs"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Emergency Contacts Directory (HOD configures; Faculty/Student can see active in-app recipients) */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-border-subtle pb-3">
          <div>
            <h2 className="font-display text-lg font-bold text-ink-primary">
              Designated In-App Emergency Recipients ({contacts.length})
            </h2>
            <p className="text-xs text-ink-secondary">
              Authorised system accounts receiving department SOS website alerts alongside the HOD.
            </p>
          </div>
        </div>

        {role === 'hod' && candidates.length > 0 && (
          <form onSubmit={handleAddEmergencyContact} className="grid gap-3 md:grid-cols-4 items-end">
            <div className="md:col-span-2">
              <label className="label-text">Authorised Faculty / HOD User</label>
              <select
                value={newContactUserId}
                onChange={(e) => setNewContactUserId(e.target.value)}
                className="select-control py-1.5 text-xs"
              >
                {candidates.map((c) => (
                  <option key={c.user_id} value={c.user_id}>
                    {c.full_name} ({c.role.toUpperCase()} — {c.email})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Emergency Role Label</label>
              <input
                type="text"
                required
                placeholder="e.g., Campus Safety Proctor"
                value={newContactRoleLabel}
                onChange={(e) => setNewContactRoleLabel(e.target.value)}
                className="input-control py-1.5 text-xs"
              />
            </div>
            <button type="submit" disabled={isAddingContact} className="btn-primary py-1.5 text-xs">
              <UserPlus className="h-3.5 w-3.5" />
              {isAddingContact ? 'Adding...' : 'Add Recipient'}
            </button>
          </form>
        )}

        {contacts.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No extra emergency contacts configured yet; department HOD and assigned faculty receive
            SOS notifications by default.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-control border border-border-subtle">
            <table className="min-w-full divide-y divide-border-subtle text-xs">
              <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                <tr>
                  <th className="px-3 py-2">Recipient</th>
                  <th className="px-3 py-2">Designation / Role Label</th>
                  <th className="px-3 py-2">Portal Role</th>
                  {role === 'hod' && <th className="px-3 py-2 text-right">Remove</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle bg-surface">
                {contacts.map((c) => (
                  <tr key={c.id}>
                    <td className="px-3 py-2">
                      <p className="font-semibold text-ink-primary">{c.full_name}</p>
                      <p className="text-[11px] text-ink-muted">{c.email}</p>
                    </td>
                    <td className="px-3 py-2 text-ink-secondary">{c.role_label}</td>
                    <td className="px-3 py-2">
                      <StatusBadge tone="neutral">{c.user_role.toUpperCase()}</StatusBadge>
                    </td>
                    {role === 'hod' && (
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => void handleDeleteContact(c.id)}
                          className="text-status-danger hover:underline inline-flex items-center gap-1"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Remove
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={confirmSendOpen}
        title="Confirm SOS Alert Submission"
        description="This will immediately create a persistent emergency incident and send website notifications to authorised recipients."
        confirmLabel={isSending ? 'Submitting...' : 'Confirm & Send SOS'}
        isSubmitting={isSending}
        onConfirm={() => void handleConfirmSendSos()}
        onCancel={() => setConfirmSendOpen(false)}
      >
        <div className="space-y-1 text-xs">
          <p>
            <strong>Category:</strong> {category}
          </p>
          <p>
            <strong>Details:</strong> {description.trim() || 'No additional description'}
          </p>
        </div>
      </ConfirmDialog>
    </div>
  );
};
