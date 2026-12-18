import React from 'react';

type BadgeTone = 'success' | 'warning' | 'danger' | 'info' | 'gold' | 'neutral';

const TONE_CLASSES: Record<BadgeTone, string> = {
  success: 'bg-status-success-bg text-status-success border-status-success/25',
  warning: 'bg-status-warning-bg text-status-warning border-status-warning/25',
  danger: 'bg-status-danger-bg text-status-danger border-status-danger/25',
  info: 'bg-status-info-bg text-status-info border-status-info/25',
  gold: 'bg-highlight-soft text-highlight border-highlight/30',
  neutral: 'bg-surface-elevated text-ink-secondary border-border-subtle',
};

interface StatusBadgeProps {
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  tone = 'neutral',
  children,
  className = '',
}) => {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-pill border px-2.5 py-0.5 text-xs font-semibold ${TONE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
};
