import React, { useCallback, useEffect, useState } from 'react';
import { BookOpen, CheckCircle2, KeyRound, Loader2, Shield, UserCheck } from 'lucide-react';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { useAuth } from '@/hooks/useAuth';
import { extractApiErrorMessage } from '@/services/api';
import { facultyPortalService } from '@/services/facultyPortalService';
import { FacultyProfile } from '@/types';

export const FacultyProfilePage: React.FC = () => {
  const { user, updateLocalUser } = useAuth();
  const [profile, setProfile] = useState<FacultyProfile | null>(null);
  const [fullName, setFullName] = useState('');
  const [specialization, setSpecialization] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await facultyPortalService.getProfile();
      setProfile(data);
      setFullName(data.full_name);
      setSpecialization(data.specialization || '');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load Faculty Profile.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    setSuccess(null);

    if (fullName.trim().length < 2) {
      setSaveError('Full name must be at least 2 characters.');
      return;
    }
    if (newPassword && newPassword.length < 8) {
      setSaveError('New password must be at least 8 characters.');
      return;
    }
    if (newPassword && !currentPassword) {
      setSaveError('Current password is required to change your password.');
      return;
    }

    setIsSaving(true);
    try {
      const updated = await facultyPortalService.updateProfile({
        full_name: fullName.trim(),
        specialization: specialization.trim(),
        current_password: newPassword ? currentPassword : undefined,
        new_password: newPassword || undefined,
      });
      setProfile(updated);
      if (user) {
        updateLocalUser({ ...user, full_name: updated.full_name });
      }
      setCurrentPassword('');
      setNewPassword('');
      setSuccess('Faculty profile updated successfully.');
    } catch (err) {
      setSaveError(extractApiErrorMessage(err, 'Unable to update Faculty profile.'));
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) return <LoadingState label="Loading Faculty profile..." />;
  if (error || !profile) {
    return (
      <ErrorBanner
        message={error || 'Profile unavailable.'}
        onRetry={() => void loadProfile()}
      />
    );
  }

  return (
    <div className="max-w-4xl space-y-6">
      <section>
        <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
          Faculty Account &amp; HOD Assignments
        </span>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">Faculty Profile</h1>
        <p className="text-sm text-ink-secondary">
          View your official department record and HOD-managed teaching assignments. Role and
          class allocations are governed exclusively by your HOD.
        </p>
      </section>

      {/* Account Overview */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
              <UserCheck className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-sans text-base font-bold text-ink-primary">
                {profile.full_name} ({profile.teacher_code})
              </h2>
              <p className="text-xs text-ink-secondary">{profile.email}</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="gold">
              <Shield className="h-3.5 w-3.5" />
              Role: {profile.role.toUpperCase()}
            </StatusBadge>
            <StatusBadge tone={profile.is_active ? 'success' : 'danger'}>
              {profile.is_active ? 'Active' : 'Inactive'}
            </StatusBadge>
            <StatusBadge tone="neutral">
              {profile.department_code} — {profile.department_name}
            </StatusBadge>
          </div>
        </div>
        <div className="flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-secondary">
          <p>
            <strong>Designation:</strong> {profile.designation}
          </p>
          <p>
            <strong>Phone:</strong> {profile.phone_number || 'Not provided'}
          </p>
          {profile.specialization && (
            <p>
              <strong>Specialization:</strong> {profile.specialization}
            </p>
          )}
        </div>
      </section>

      {/* Read-only HOD Assignments */}
      <section className="card-surface p-6 space-y-3">
        <h2 className="font-display text-lg font-bold text-ink-primary flex items-center gap-2">
          <BookOpen className="h-5 w-5 text-brand-gold-hover" />
          Assigned Subjects &amp; Classes ({profile.assignments.length})
        </h2>
        {profile.assignments.length === 0 ? (
          <p className="text-xs text-ink-muted">No HOD class assignments recorded yet.</p>
        ) : (
          <>
            <div className="space-y-2 sm:hidden">
              {profile.assignments.map((a) => (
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
                  <p className="text-[11px] text-ink-muted">
                    AY {a.academic_year_label.replace(/-/g, '–')}
                  </p>
                </div>
              ))}
            </div>
            <div className="hidden sm:block overflow-x-auto rounded-control border border-border-subtle">
            <table className="min-w-full divide-y divide-border-subtle text-xs">
              <thead className="bg-surface-elevated text-left text-[11px] font-semibold uppercase tracking-wider text-ink-secondary">
                <tr>
                  <th className="px-3 py-2">Subject</th>
                  <th className="px-3 py-2">Class &amp; Section</th>
                  <th className="px-3 py-2">Academic Year</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle bg-surface">
                {profile.assignments.map((a) => (
                  <tr key={a.assignment_id}>
                    <td className="px-3 py-2 font-semibold text-ink-primary">
                      {a.subject_name}
                      {a.subject_code ? ` (${a.subject_code})` : ''}
                    </td>
                    <td className="px-3 py-2 text-ink-secondary">
                      Class {a.class_code} -{' '}
                      {a.section_name.startsWith('Section') ? a.section_name : `Section ${a.section_name}`}
                    </td>
                    <td className="px-3 py-2 text-ink-muted">
                      AY {a.academic_year_label.replace(/-/g, '–')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </>
        )}
      </section>

      {/* Editable Safe Fields */}
      <form onSubmit={handleSave} className="card-surface p-6 space-y-4">
        <h2 className="font-display text-lg font-bold text-ink-primary flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-brand-gold-hover" />
          Update Personal Details &amp; Password
        </h2>

        {saveError && (
          <div role="alert" className="rounded-control border border-status-danger/30 bg-status-danger-bg px-3.5 py-2.5 text-xs text-status-danger">
            {saveError}
          </div>
        )}
        {success && (
          <div className="flex items-center gap-2 rounded-control border border-status-success/30 bg-status-success-bg px-3.5 py-2.5 text-xs text-status-success">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="fac-name" className="label-text">Display Name *</label>
            <input
              id="fac-name"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="input-control"
            />
          </div>
          <div>
            <label htmlFor="fac-spec" className="label-text">Specialization</label>
            <input
              id="fac-spec"
              type="text"
              maxLength={150}
              value={specialization}
              onChange={(e) => setSpecialization(e.target.value)}
              className="input-control"
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 border-t border-border-subtle pt-4">
          <div>
            <label htmlFor="fac-cur-pwd" className="label-text">Current Password (for password change)</label>
            <input
              id="fac-cur-pwd"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="input-control"
            />
          </div>
          <div>
            <label htmlFor="fac-new-pwd" className="label-text">New Password (min 8 chars)</label>
            <input
              id="fac-new-pwd"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="input-control"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={isSaving} className="btn-primary px-5 py-2 text-xs">
            {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Save Profile'}
          </button>
        </div>
      </form>
    </div>
  );
};
