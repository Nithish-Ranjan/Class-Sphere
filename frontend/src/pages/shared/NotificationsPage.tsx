import React, { useCallback, useEffect, useState } from 'react';
import { Bell, CheckCheck, ExternalLink, RefreshCw } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { useAuth } from '@/hooks/useAuth';
import { extractApiErrorMessage } from '@/services/api';
import { notificationsSosService } from '@/services/notificationsSosService';
import { NotificationItem, NotificationListResponse } from '@/types';

function typeMeta(type: string): {
  label: string;
  tone: 'danger' | 'warning' | 'info' | 'success' | 'neutral';
} {
  if (type === 'student_sos') return { label: 'Student SOS', tone: 'danger' };
  if (type === 'faculty_sos') return { label: 'Faculty SOS', tone: 'danger' };
  if (type === 'sos_update') return { label: 'SOS Update', tone: 'info' };
  if (type === 'attendance_update') return { label: 'Attendance', tone: 'success' };
  if (type === 'hod_announcement') return { label: 'Timetable Notice', tone: 'warning' };
  return { label: type, tone: 'neutral' };
}

export const NotificationsPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState<NotificationListResponse | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadNotifications = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await notificationsSosService.listNotifications(unreadOnly);
      setData(res);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load website notifications.'));
    } finally {
      setIsLoading(false);
    }
  }, [unreadOnly]);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (item: NotificationItem) => {
    try {
      await notificationsSosService.markRead(item.id);
      await loadNotifications();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to mark notification as read.'));
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationsSosService.markAllRead();
      await loadNotifications();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to mark notifications as read.'));
    }
  };

  const openRelatedLink = async (item: NotificationItem) => {
    if (!item.is_read) {
      await handleMarkRead(item);
    }
    if (item.related_entity_type === 'sos_incident') {
      if (user?.role === 'hod') navigate('/sos');
      else if (user?.role === 'teacher') navigate('/faculty/sos');
      else navigate('/student/sos');
    } else if (
      item.related_entity_type === 'attendance_session' ||
      item.related_entity_type === 'attendance_record'
    ) {
      navigate(user?.role === 'student' ? '/student/attendance' : '/faculty/attendance');
    } else if (item.related_entity_type === 'timetable_version') {
      navigate(user?.role === 'teacher' ? '/faculty/timetable' : '/timetables');
    }
  };

  if (isLoading) return <LoadingState label="Loading in-app notifications..." />;
  if (error || !data) {
    return (
      <ErrorBanner
        message={error || 'Unable to load notifications.'}
        onRetry={() => void loadNotifications()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold-hover">
            Website In-App Inbox
          </span>
          <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
            Notifications ({data.unread_count} Unread)
          </h1>
          <p className="text-sm text-ink-secondary">
            Real PostgreSQL-persisted alerts for SOS incidents, attendance updates, and HOD
            timetable notices.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setUnreadOnly((prev) => !prev)}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            {unreadOnly ? 'Show All' : 'Unread Only'}
          </button>
          {data.unread_count > 0 && (
            <button
              type="button"
              onClick={() => void handleMarkAllRead()}
              className="btn-primary px-3 py-1.5 text-xs"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              Mark All Read
            </button>
          )}
          <button
            type="button"
            aria-label="Refresh notifications"
            onClick={() => void loadNotifications()}
            className="btn-ghost px-2.5 py-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
      </section>

      {data.items.length === 0 ? (
        <EmptyState
          icon={<Bell className="h-6 w-6" />}
          title={unreadOnly ? 'No unread notifications' : 'No notifications yet'}
          description="Only notifications generated by actual SOS alerts, attendance actions, or HOD announcements appear here."
        />
      ) : (
        <div className="space-y-3">
          {data.items.map((item) => {
            const meta = typeMeta(item.notification_type);
            return (
              <article
                key={item.id}
                className={`card-surface p-5 space-y-2 transition-colors ${
                  !item.is_read ? 'border-brand-gold/45 bg-brand-soft/25' : ''
                }`}
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                    {!item.is_read && <StatusBadge tone="gold">Unread</StatusBadge>}
                    {item.acknowledgement_status && (
                      <StatusBadge
                        tone={
                          item.acknowledgement_status === 'resolved'
                            ? 'success'
                            : item.acknowledgement_status === 'acknowledged'
                              ? 'info'
                              : 'danger'
                        }
                      >
                        SOS: {item.acknowledgement_status.toUpperCase()}
                      </StatusBadge>
                    )}
                    <h2 className="font-sans text-sm font-bold text-ink-primary">{item.title}</h2>
                  </div>
                  <span className="font-mono text-[11px] text-ink-muted">
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>

                <p className="text-xs leading-relaxed text-ink-secondary">{item.message}</p>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px]">
                  <span className="text-ink-muted">
                    {item.sender_name ? `From: ${item.sender_name}` : 'System event'}
                  </span>
                  <div className="flex items-center gap-2">
                    {item.related_entity_type && (
                      <button
                        type="button"
                        onClick={() => void openRelatedLink(item)}
                        className="btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        <ExternalLink className="h-3 w-3" />
                        Open Related Record
                      </button>
                    )}
                    {!item.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(item)}
                        className="btn-ghost px-2.5 py-1 text-[11px]"
                      >
                        Mark Read
                      </button>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
