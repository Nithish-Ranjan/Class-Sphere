import React from 'react';

interface BrandLogoProps {
  compact?: boolean;
  subtitle?: string | null;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({
  compact = false,
  subtitle = 'Academic Platform',
}) => {
  return (
    <div className="inline-flex items-center gap-3">
      <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-gold text-white shadow-sm ring-1 ring-highlight/30">
        <svg
          viewBox="0 0 32 32"
          className="h-6 w-6"
          fill="none"
          aria-hidden="true"
        >
          <circle cx="16" cy="16" r="11" stroke="currentColor" strokeWidth="2.2" />
          <path
            d="M6.5 16H25.5M16 5.5C19 9 20.5 12.5 20.5 16C20.5 19.5 19 23 16 26.5C13 23 11.5 19.5 11.5 16C11.5 12.5 13 9 16 5.5Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <span className="font-display text-xl font-bold tracking-tight text-ink-primary block">
            Class Sphere
          </span>
          {subtitle && (
            <span className="text-[11px] font-semibold uppercase tracking-[0.15em] text-brand-gold block">
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
};
