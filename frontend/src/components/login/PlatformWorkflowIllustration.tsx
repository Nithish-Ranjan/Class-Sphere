import React from 'react';
import {
  Building2,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Cpu,
  HelpCircle,
  PlayCircle,
  ScanFace,
  ShieldCheck,
  UserCheck,
  XCircle,
} from 'lucide-react';

interface WorkflowStepItem {
  step: string;
  title: string;
  detail: string;
  actor: string;
  icon: React.ReactNode;
  delayMs: number;
}

const WORKFLOW_STEPS: WorkflowStepItem[] = [
  {
    step: '01',
    title: 'Student Consent & Enrollment',
    detail: 'Student consents and registers a reference portrait for local ArcFace embedding storage.',
    actor: 'Student Portal',
    icon: <ScanFace className="h-4 w-4 text-brand-gold-hover" />,
    delayMs: 60,
  },
  {
    step: '02',
    title: 'Faculty Opens Session',
    detail: 'Instructor starts an active attendance window linked to the HOD-verified timetable.',
    actor: 'Faculty Portal',
    icon: <PlayCircle className="h-4 w-4 text-brand-gold-hover" />,
    delayMs: 120,
  },
  {
    step: '03',
    title: 'Live Selfie Submission',
    detail: 'Student submits a fresh selfie only while the session window remains open.',
    actor: 'Student Portal',
    icon: <UserCheck className="h-4 w-4 text-brand-gold-hover" />,
    delayMs: 180,
  },
  {
    step: '04',
    title: 'Classroom Photo AI Check',
    detail: 'Faculty uploads a classroom photo checked locally with YOLOv8 face detection & ArcFace.',
    actor: 'Local CPU Inference',
    icon: <Camera className="h-4 w-4 text-brand-gold-hover" />,
    delayMs: 240,
  },
  {
    step: '05',
    title: 'Three-State Classification',
    detail: 'Matches classify deterministically as Present, Not Sure (Manual Review), or Absent.',
    actor: 'Verification Engine',
    icon: <Cpu className="h-4 w-4 text-brand-gold-hover" />,
    delayMs: 300,
  },
  {
    step: '06',
    title: 'Faculty Review & HOD Oversight',
    detail: 'Faculty resolves uncertain records; HOD governs timetables, logs, and SOS alerts.',
    actor: 'Faculty & HOD',
    icon: <Building2 className="h-4 w-4 text-brand-gold-hover" />,
    delayMs: 360,
  },
];

export const PlatformWorkflowIllustration: React.FC = () => {
  return (
    <div className="w-full max-w-2xl mx-auto space-y-5">
      {/* Architecture Diagram Card */}
      <div className="card-elevated overflow-hidden bg-surface/95 p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-4">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-soft text-brand-gold-hover">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-ink-primary">
                How Class Sphere Works
              </p>
              <p className="text-[11px] text-ink-secondary">
                Two-photo attendance verification &amp; departmental academic workflow
              </p>
            </div>
          </div>
          <span className="rounded-full border border-brand-gold/25 bg-brand-soft px-2.5 py-1 text-[11px] font-semibold text-brand-gold-hover">
            YOLOv8 Face + ArcFace ONNX
          </span>
        </div>

        {/* SVG Flow Summary Banner */}
        <div className="my-4 rounded-control border border-border-subtle bg-surface-elevated/60 px-3 py-3">
          <svg
            viewBox="0 0 640 76"
            className="h-auto w-full"
            role="img"
            aria-label="Class Sphere verification flow from Student Enrollment through Faculty Session and Classroom Check to Present, Not Sure, or Absent outcomes"
          >
            {/* Connector Lines */}
            <line
              x1="120"
              y1="38"
              x2="255"
              y2="38"
              stroke="rgb(var(--color-brand-primary))"
              strokeWidth="2"
              className="anim-flow-dash"
            />
            <line
              x1="285"
              y1="38"
              x2="420"
              y2="38"
              stroke="rgb(var(--color-brand-primary))"
              strokeWidth="2"
              className="anim-flow-dash"
            />
            <line
              x1="450"
              y1="38"
              x2="525"
              y2="38"
              stroke="rgb(var(--color-brand-primary))"
              strokeWidth="2"
              className="anim-flow-dash"
            />

            {/* Node 1 */}
            <rect
              x="8"
              y="14"
              width="116"
              height="48"
              rx="10"
              fill="rgb(var(--color-bg-surface))"
              stroke="rgb(var(--color-border-strong))"
              strokeWidth="1.5"
            />
            <text
              x="66"
              y="34"
              textAnchor="middle"
              fill="rgb(var(--color-text-primary))"
              fontSize="11"
              fontWeight="700"
            >
              1. Reference
            </text>
            <text
              x="66"
              y="49"
              textAnchor="middle"
              fill="rgb(var(--color-text-muted))"
              fontSize="9.5"
            >
              Student Face
            </text>

            {/* Node 2 */}
            <rect
              x="174"
              y="14"
              width="126"
              height="48"
              rx="10"
              fill="rgb(var(--color-bg-surface))"
              stroke="rgb(var(--color-border-strong))"
              strokeWidth="1.5"
            />
            <text
              x="237"
              y="34"
              textAnchor="middle"
              fill="rgb(var(--color-text-primary))"
              fontSize="11"
              fontWeight="700"
            >
              2. Live Selfie
            </text>
            <text
              x="237"
              y="49"
              textAnchor="middle"
              fill="rgb(var(--color-text-muted))"
              fontSize="9.5"
            >
              Open Session
            </text>

            {/* Node 3 */}
            <rect
              x="348"
              y="14"
              width="130"
              height="48"
              rx="10"
              fill="rgb(var(--color-bg-surface))"
              stroke="rgb(var(--color-brand-primary))"
              strokeWidth="1.8"
            />
            <text
              x="413"
              y="34"
              textAnchor="middle"
              fill="rgb(var(--color-text-primary))"
              fontSize="11"
              fontWeight="700"
            >
              3. Class Photo
            </text>
            <text
              x="413"
              y="49"
              textAnchor="middle"
              fill="rgb(var(--color-brand-primary-hover))"
              fontSize="9.5"
              fontWeight="600"
            >
              YOLO + ArcFace
            </text>

            {/* Outcome Hub */}
            <rect
              x="522"
              y="10"
              width="110"
              height="56"
              rx="10"
              fill="rgb(var(--color-brand-soft))"
              stroke="rgb(var(--color-brand-primary))"
              strokeWidth="1.5"
            />
            <text
              x="577"
              y="31"
              textAnchor="middle"
              fill="rgb(var(--color-brand-primary-hover))"
              fontSize="10.5"
              fontWeight="700"
            >
              Decision Audit
            </text>
            <text
              x="577"
              y="45"
              textAnchor="middle"
              fill="rgb(var(--color-text-secondary))"
              fontSize="9"
            >
              Faculty &amp; HOD Sync
            </text>
            <circle
              cx="536"
              cy="56"
              r="3"
              fill="rgb(var(--color-status-success))"
              className="anim-soft-glow"
            />
            <circle cx="546" cy="56" r="3" fill="rgb(var(--color-status-warning))" />
            <circle cx="556" cy="56" r="3" fill="rgb(var(--color-status-danger))" />
          </svg>
        </div>

        {/* 6 Workflow Step Cards */}
        <div className="grid gap-3 sm:grid-cols-2">
          {WORKFLOW_STEPS.map((item) => (
            <div
              key={item.step}
              style={{ animationDelay: `${item.delayMs}ms` }}
              className="anim-workflow-enter rounded-control border border-border-subtle bg-surface p-3.5 transition-colors hover:border-brand-gold/45"
            >
              <div className="flex items-start gap-3">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-soft">
                  {item.icon}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-bold text-brand-gold-hover">
                      STEP {item.step}
                    </span>
                    <span className="rounded bg-surface-elevated px-1.5 py-0.5 text-[10px] font-semibold text-ink-secondary">
                      {item.actor}
                    </span>
                  </div>
                  <h3 className="mt-0.5 text-xs font-bold text-ink-primary">
                    {item.title}
                  </h3>
                  <p className="mt-1 text-[11px] leading-relaxed text-ink-secondary">
                    {item.detail}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Honest Outcome Legend */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-3.5 text-[11px]">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-status-success-bg px-2.5 py-1 font-semibold text-status-success">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Present (Both checks match)
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-status-warning-bg px-2.5 py-1 font-semibold text-status-warning">
              <HelpCircle className="h-3.5 w-3.5" />
              Not Sure (Manual Review)
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-status-danger-bg px-2.5 py-1 font-semibold text-status-danger">
              <XCircle className="h-3.5 w-3.5" />
              Absent (After session close)
            </span>
          </div>
          <span className="inline-flex items-center gap-1 text-ink-muted">
            <ClipboardCheck className="h-3.5 w-3.5" />
            Local biometrics • Consent required
          </span>
        </div>
      </div>
    </div>
  );
};
