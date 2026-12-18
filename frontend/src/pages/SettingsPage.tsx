import React, { useState } from 'react';
import { CheckCircle2, KeyRound, Loader2, Shield, UserCheck } from 'lucide-react';
import { StatusBadge } from '@/components/common/StatusBadge';
import { useAuth } from '@/hooks/useAuth';
import { extractApiErrorMessage } from '@/services/api';
import { authService } from '@/services/authService';

export const SettingsPage: React.FC = () => {
  const { user, updateLocalUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setSuccess(null);

    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }

    if (newPassword && newPassword.length < 8) {
      setError('New password must be at least 8 characters long.');
      return;
    }

    if (newPassword && !currentPassword) {
      setError('Please provide your current password to set a new password.');
      return;
    }

    setIsSaving(true);
    try {
      const updated = await authService.updateSettings({
        full_name: fullName.trim(),
        current_password: newPassword ? currentPassword : undefined,
        new_password: newPassword || undefined,
      });
      updateLocalUser(updated);
      setCurrentPassword('');
      setNewPassword('');
      setSuccess('Settings updated successfully.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to update settings.'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
          HOD Account Settings
        </h1>
        <p className="mt-1 text-sm text-ink-secondary">
          Manage your Head of Department profile details and portal credentials.
        </p>
      </div>

      {/* Account Summary Card */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
              <UserCheck className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-sans text-base font-bold text-ink-primary">
                {user?.full_name}
              </h2>
              <p className="text-xs text-ink-secondary">{user?.email}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge tone="gold">
              <Shield className="h-3.5 w-3.5" />
              Role: {user?.role.toUpperCase()}
            </StatusBadge>
            <StatusBadge tone="neutral">
              {user?.department_name || 'All Departments'}
            </StatusBadge>
          </div>
        </div>
      </section>

      {/* Update Form */}
      <form onSubmit={handleSave} className="card-surface p-6 space-y-5">
        <h2 className="font-display text-lg font-bold text-ink-primary flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-brand-gold-hover" />
          Profile &amp; Security
        </h2>

        {error && (
          <div
            role="alert"
            className="rounded-control border border-status-danger/30 bg-status-danger-bg px-4 py-3 text-sm text-status-danger"
          >
            {error}
          </div>
        )}

        {success && (
          <div
            role="status"
            className="flex items-center gap-2 rounded-control border border-status-success/30 bg-status-success-bg px-4 py-3 text-sm font-medium text-status-success"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <div>
          <label htmlFor="settings-fullname" className="label-text">
            Full Name
          </label>
          <input
            id="settings-fullname"
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="input-control"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2 border-t border-border-subtle pt-4">
          <div>
            <label htmlFor="settings-current-pw" className="label-text">
              Current Password (optional)
            </label>
            <input
              id="settings-current-pw"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Required only when changing password"
              className="input-control"
            />
          </div>
          <div>
            <label htmlFor="settings-new-pw" className="label-text">
              New Password (optional)
            </label>
            <input
              id="settings-new-pw"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="input-control"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={isSaving} className="btn-primary">
            {isSaving && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>{isSaving ? 'Saving Changes...' : 'Save Settings'}</span>
          </button>
        </div>
      </form>
    </div>
  );
};
