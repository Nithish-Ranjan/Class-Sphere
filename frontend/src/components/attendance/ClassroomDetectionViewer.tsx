import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  EyeOff,
  HelpCircle,
  ScanFace,
  UserCheck,
  UserX,
} from 'lucide-react';
import { StatusBadge } from '@/components/common/StatusBadge';
import { attendanceService } from '@/services/attendanceService';
import { AttendanceRecord, DetectedFaceOverlay } from '@/types';

interface ClassroomDetectionViewerProps {
  sessionId: number;
  photoUploaded: boolean;
  photoUploadedAt: string | null;
  imageWidth: number | null | undefined;
  imageHeight: number | null | undefined;
  processingMs: number | null | undefined;
  detectedFaces: DetectedFaceOverlay[];
  records: AttendanceRecord[];
  onReviewRecord: (record: AttendanceRecord) => void;
}

const BOX_STYLES: Record<
  DetectedFaceOverlay['status'],
  { border: string; badge: string; ring: string; tagText: string }
> = {
  verified: {
    border: 'border-emerald-500 bg-emerald-500/10 hover:bg-emerald-500/20',
    badge: 'bg-emerald-600 text-white',
    ring: 'ring-2 ring-emerald-300 shadow-lg',
    tagText: 'Verified',
  },
  uncertain: {
    border: 'border-amber-500 bg-amber-500/15 hover:bg-amber-500/25',
    badge: 'bg-amber-600 text-white',
    ring: 'ring-2 ring-amber-300 shadow-lg',
    tagText: 'NOT SURE',
  },
  unidentified: {
    border: 'border-slate-400 bg-slate-500/10 hover:bg-slate-500/20',
    badge: 'bg-slate-600 text-white',
    ring: 'ring-2 ring-slate-300 shadow-lg',
    tagText: 'Unidentified',
  },
};

export const ClassroomDetectionViewer: React.FC<ClassroomDetectionViewerProps> = ({
  sessionId,
  photoUploaded,
  photoUploadedAt,
  imageWidth,
  imageHeight,
  processingMs,
  detectedFaces,
  records,
  onReviewRecord,
}) => {
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [naturalSize, setNaturalSize] = useState<{ w: number; h: number } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedFaceIdx, setSelectedFaceIdx] = useState<number | null>(null);
  const [showLabels, setShowLabels] = useState<boolean>(true);

  useEffect(() => {
    if (!photoUploaded) {
      setPhotoUrl(null);
      setSelectedFaceIdx(null);
      return;
    }

    let active = true;
    let objectUrl: string | null = null;
    setLoadError(null);

    attendanceService
      .fetchClassroomPhotoBlobUrl(sessionId)
      .then((url) => {
        objectUrl = url;
        if (active) {
          setPhotoUrl(url);
        } else {
          URL.revokeObjectURL(url);
        }
      })
      .catch(() => {
        if (active) setLoadError('Unable to load stored classroom photograph.');
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [sessionId, photoUploaded, photoUploadedAt]);

  useEffect(() => {
    if (detectedFaces.length > 0) {
      setSelectedFaceIdx((prev) =>
        prev !== null && detectedFaces.some((f) => f.face_index === prev)
          ? prev
          : detectedFaces[0].face_index
      );
    } else {
      setSelectedFaceIdx(null);
    }
  }, [detectedFaces]);

  const counts = useMemo(() => {
    let verified = 0;
    let uncertain = 0;
    let unidentified = 0;
    for (const f of detectedFaces) {
      if (f.status === 'verified') verified += 1;
      else if (f.status === 'uncertain') uncertain += 1;
      else unidentified += 1;
    }
    return { total: detectedFaces.length, verified, uncertain, unidentified };
  }, [detectedFaces]);

  if (!photoUploaded) {
    return null;
  }

  const refW = imageWidth || naturalSize?.w || 0;
  const refH = imageHeight || naturalSize?.h || 0;
  const selectedFace =
    detectedFaces.find((f) => f.face_index === selectedFaceIdx) || null;
  const linkedRecord = selectedFace?.attendance_record_id
    ? records.find((r) => r.id === selectedFace.attendance_record_id) || null
    : selectedFace?.matched_student_id
      ? records.find((r) => r.student_id === selectedFace.matched_student_id) || null
      : null;

  return (
    <div className="space-y-4 rounded-card border border-border-subtle bg-surface-elevated/35 p-4 sm:p-5">
      {/* Header & Visual Legend */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ScanFace className="h-5 w-5 text-brand-gold" />
          <div>
            <h3 className="font-display text-base font-bold text-ink-primary">
              Visual Face Detection &amp; Identity Matching
            </h3>
            <p className="text-xs text-ink-secondary">
              Click any detected face box to inspect student details or resolve uncertain matches.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {processingMs ? (
            <span className="rounded-pill border border-border-subtle bg-surface px-2.5 py-0.5 text-[11px] font-medium text-ink-secondary">
              Processed in {(processingMs / 1000).toFixed(2)}s
            </span>
          ) : null}
          <button
            type="button"
            onClick={() => setShowLabels((prev) => !prev)}
            className="btn-secondary min-h-[32px] px-2.5 py-1 text-xs"
          >
            {showLabels ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
            {showLabels ? 'Compact Boxes' : 'Show Labels'}
          </button>
        </div>
      </div>

      {/* Simple Detection Summary Strip */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <div className="rounded-control border border-border-subtle bg-surface px-3 py-2">
          <p className="text-[11px] uppercase tracking-wider text-ink-muted">Faces Detected</p>
          <p className="font-display text-xl font-bold text-ink-primary">{counts.total}</p>
        </div>
        <div className="rounded-control border border-emerald-500/30 bg-emerald-50/70 px-3 py-2">
          <p className="text-[11px] uppercase tracking-wider text-emerald-800">Verified (Green)</p>
          <p className="font-display text-xl font-bold text-emerald-700">{counts.verified}</p>
        </div>
        <div className="rounded-control border border-amber-500/35 bg-amber-50/75 px-3 py-2">
          <p className="text-[11px] uppercase tracking-wider text-amber-800">Not Sure (Amber)</p>
          <p className="font-display text-xl font-bold text-amber-700">{counts.uncertain}</p>
        </div>
        <div className="rounded-control border border-slate-400/35 bg-slate-100/75 px-3 py-2">
          <p className="text-[11px] uppercase tracking-wider text-slate-700">Unidentified (Grey)</p>
          <p className="font-display text-xl font-bold text-slate-700">{counts.unidentified}</p>
        </div>
      </div>

      {loadError ? (
        <div className="rounded-control border border-status-danger/30 bg-status-danger-bg px-4 py-3 text-xs text-status-danger">
          {loadError}
        </div>
      ) : !photoUrl ? (
        <div className="flex h-64 items-center justify-center rounded-control border border-border-subtle bg-surface text-xs text-ink-muted">
          Loading classroom photograph...
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-12">
          {/* Interactive Classroom Photo + Bounding Box Overlay */}
          <div className="xl:col-span-8">
            <div className="relative overflow-hidden rounded-control border border-border-strong bg-slate-900">
              <img
                src={photoUrl}
                alt="Uploaded classroom photograph with detected student faces"
                onLoad={(e) => {
                  const img = e.currentTarget;
                  if (img.naturalWidth && img.naturalHeight) {
                    setNaturalSize({ w: img.naturalWidth, h: img.naturalHeight });
                  }
                }}
                className="block h-auto w-full select-none"
              />

              {refW > 0 && refH > 0 && (
                <div className="pointer-events-none absolute inset-0">
                  {detectedFaces.map((face) => {
                    const [x1, y1, x2, y2] = face.bbox_xyxy;
                    const leftPct = Math.max(0, Math.min(100, (x1 / refW) * 100));
                    const topPct = Math.max(0, Math.min(100, (y1 / refH) * 100));
                    const widthPct = Math.max(0.8, Math.min(100 - leftPct, ((x2 - x1) / refW) * 100));
                    const heightPct = Math.max(0.8, Math.min(100 - topPct, ((y2 - y1) / refH) * 100));
                    const style = BOX_STYLES[face.status];
                    const isSelected = selectedFaceIdx === face.face_index;
                    const compactMode = !showLabels || detectedFaces.length >= 25;

                    return (
                      <button
                        key={face.face_index}
                        type="button"
                        onClick={() => setSelectedFaceIdx(face.face_index)}
                        title={face.label}
                        aria-label={`Inspect face #${face.face_index + 1}: ${face.label}`}
                        style={{
                          left: `${leftPct}%`,
                          top: `${topPct}%`,
                          width: `${widthPct}%`,
                          height: `${heightPct}%`,
                        }}
                        className={`pointer-events-auto absolute rounded border-2 transition-all focus:outline-none ${style.border} ${
                          isSelected ? style.ring : ''
                        }`}
                      >
                        <span
                          className={`absolute -top-5 left-0 max-w-[180px] truncate rounded px-1.5 py-0.5 text-[10px] font-semibold leading-none shadow-sm ${style.badge} ${
                            compactMode && !isSelected ? 'opacity-90' : ''
                          }`}
                        >
                          {compactMode && !isSelected
                            ? face.status === 'verified'
                              ? face.matched_student_code || `#${face.face_index + 1}`
                              : face.status === 'uncertain'
                                ? '?'
                                : `#${face.face_index + 1}`
                            : face.status === 'verified'
                              ? face.matched_student_name || face.label
                              : face.status === 'uncertain'
                                ? 'NOT SURE'
                                : 'Unidentified'}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-4 text-[11px] text-ink-secondary">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-emerald-600" />
                Green: Verified (&gt; 85% calibrated confidence)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-amber-500" />
                Amber: NOT SURE (&le; 85%, ambiguous, or low quality)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-slate-500" />
                Grey: Unidentified face
              </span>
            </div>
          </div>

          {/* Selected Face Details Inspector */}
          <div className="xl:col-span-4">
            <div className="h-full rounded-control border border-border-subtle bg-surface p-4 space-y-3">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Selected Face Details
              </h4>

              {!selectedFace ? (
                <p className="text-xs text-ink-muted">
                  Click any bounding box on the classroom photo to inspect its matching details.
                </p>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {selectedFace.status === 'verified' ? (
                        <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0" />
                      ) : selectedFace.status === 'uncertain' ? (
                        <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0" />
                      ) : (
                        <HelpCircle className="h-5 w-5 text-slate-500 shrink-0" />
                      )}
                      <div>
                        <p className="text-sm font-bold text-ink-primary">
                          {selectedFace.matched_student_name || selectedFace.label}
                        </p>
                        <p className="text-[11px] font-mono text-ink-muted">
                          Face #{selectedFace.face_index + 1}
                          {selectedFace.matched_student_code
                            ? ` • ${selectedFace.matched_student_code}`
                            : ''}
                        </p>
                      </div>
                    </div>

                    <StatusBadge
                      tone={
                        selectedFace.status === 'verified'
                          ? 'success'
                          : selectedFace.status === 'uncertain'
                            ? 'warning'
                            : 'neutral'
                      }
                    >
                      {BOX_STYLES[selectedFace.status].tagText}
                    </StatusBadge>
                  </div>

                  {selectedFace.matched_student_id ? (
                    <div className="rounded-control border border-border-subtle bg-surface-elevated/45 p-3 text-xs space-y-1.5">
                      <div className="flex justify-between gap-2">
                        <span className="text-ink-muted">Student Name</span>
                        <span className="font-semibold text-ink-primary">
                          {selectedFace.matched_student_name}
                        </span>
                      </div>
                      <div className="flex justify-between gap-2">
                        <span className="text-ink-muted">Student ID</span>
                        <span className="font-mono font-semibold text-ink-primary">
                          {selectedFace.matched_student_code}
                        </span>
                      </div>
                      {selectedFace.matched_batch && (
                        <div className="flex justify-between gap-2">
                          <span className="text-ink-muted">Batch</span>
                          <span className="font-medium text-ink-primary">
                            {selectedFace.matched_batch}
                          </span>
                        </div>
                      )}
                      {selectedFace.calibrated_confidence_pct !== null && (
                        <div className="flex justify-between gap-2">
                          <span className="text-ink-muted">Calibrated Confidence</span>
                          <span className="font-semibold text-ink-primary">
                            {selectedFace.calibrated_confidence_pct.toFixed(1)}%
                          </span>
                        </div>
                      )}
                      {linkedRecord && (
                        <div className="flex justify-between gap-2">
                          <span className="text-ink-muted">Session Status</span>
                          <span className="font-semibold uppercase text-ink-primary">
                            {linkedRecord.final_status.replace('_', ' ')}
                          </span>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="rounded-control border border-border-subtle bg-surface-elevated/45 p-3 text-xs text-ink-secondary flex items-start gap-2">
                      <UserX className="h-4 w-4 text-ink-muted shrink-0 mt-0.5" />
                      <span>
                        {selectedFace.quality_note ||
                          'This detected face could not be matched to a registered student in this section.'}
                      </span>
                    </div>
                  )}

                  {selectedFace.quality_note && selectedFace.matched_student_id && (
                    <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-control px-3 py-2">
                      {selectedFace.quality_note}
                    </p>
                  )}

                  {linkedRecord && (
                    <button
                      type="button"
                      onClick={() => onReviewRecord(linkedRecord)}
                      className="btn-secondary w-full text-xs"
                    >
                      <UserCheck className="h-3.5 w-3.5" />
                      Review / Adjust Student Attendance
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
