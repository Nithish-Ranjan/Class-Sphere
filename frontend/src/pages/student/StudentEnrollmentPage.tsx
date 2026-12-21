import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Loader2,
  ShieldCheck,
  Trash2,
  Upload,
  UserCheck,
} from 'lucide-react';
import { ErrorBanner } from '@/components/common/ErrorBanner';
import { LoadingState } from '@/components/common/LoadingState';
import { StatusBadge } from '@/components/common/StatusBadge';
import { extractApiErrorMessage } from '@/services/api';
import { studentService } from '@/services/studentService';
import { FaceEnrollmentResponse, StudentProfile } from '@/types';
import { formatAcademicYear, formatClassSection } from '@/utils/formatters';

export const StudentEnrollmentPage: React.FC = () => {
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [isUpdatingConsent, setIsUpdatingConsent] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [showReenrollForm, setShowReenrollForm] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [enrollResult, setEnrollResult] = useState<FaceEnrollmentResponse | null>(null);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  }, []);

  useEffect(() => {
    return () => {
      stopCamera();
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [stopCamera, previewUrl]);

  const loadProfile = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const data = await studentService.getMyProfile();
      setProfile(data);
    } catch (err) {
      setLoadError(extractApiErrorMessage(err, 'Failed to load student profile.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  const handleFilePick = (file: File | null) => {
    setActionError(null);
    setEnrollResult(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(file ? URL.createObjectURL(file) : null);
  };

  const handleStartCamera = async () => {
    setActionError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
      });
      streamRef.current = stream;
      setCameraActive(true);
      window.setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 50);
    } catch {
      setActionError(
        'Unable to access camera in this browser. You can upload a clear JPG or PNG portrait instead.'
      );
    }
  };

  const handleCaptureSnapshot = () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], `reference_${Date.now()}.jpg`, {
          type: 'image/jpeg',
        });
        handleFilePick(file);
        stopCamera();
      },
      'image/jpeg',
      0.92
    );
  };

  const handleConsentChange = async (consentGiven: boolean, manualOnly?: boolean) => {
    setIsUpdatingConsent(true);
    setActionError(null);
    setEnrollResult(null);
    try {
      const updated = await studentService.updateConsent({
        consent_given: consentGiven,
        manual_attendance_only: manualOnly,
      });
      setProfile(updated);
      if (!consentGiven) {
        handleFilePick(null);
        stopCamera();
      }
    } catch (err) {
      setActionError(extractApiErrorMessage(err, 'Failed to update consent preferences.'));
    } finally {
      setIsUpdatingConsent(false);
    }
  };

  const handleUploadReference = async () => {
    if (!selectedFile) return;
    setIsUploading(true);
    setActionError(null);
    setEnrollResult(null);
    try {
      const res = await studentService.enrollFace(selectedFile);
      setEnrollResult(res);
      setProfile(res.student);
      setShowReenrollForm(false);
    } catch (err) {
      setActionError(
        extractApiErrorMessage(
          err,
          'Face validation failed. Please upload a clear single-person portrait.'
        )
      );
      void loadProfile();
    } finally {
      setIsUploading(false);
    }
  };

  if (isLoading) return <LoadingState label="Loading student portal..." />;
  if (loadError || !profile) {
    return (
      <ErrorBanner
        message={loadError || 'Student profile unavailable.'}
        onRetry={() => void loadProfile()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-brand-gold">
          Student Biometric Governance &amp; Enrollment
        </span>
        <h1 className="font-display text-2xl font-bold text-ink-primary sm:text-3xl">
          {profile.full_name} ({profile.student_code})
        </h1>
        <p className="text-sm text-ink-secondary">
          {formatClassSection(profile.class_code || profile.class_name, profile.section_name)} • AY{' '}
          {formatAcademicYear(profile.academic_year_label)}
          {profile.batch ? ` • Batch ${profile.batch}` : ''}
        </p>
      </section>

      {/* Transparent Face-Data Notice */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle pb-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-brand-gold" />
            <h2 className="font-display text-lg font-bold text-ink-primary">
              1. Biometric Usage Notice &amp; Consent
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {profile.biometric_consent ? (
              <StatusBadge tone="success">Consent Granted</StatusBadge>
            ) : profile.manual_attendance_only ? (
              <StatusBadge tone="info">Manual Alternative Active</StatusBadge>
            ) : (
              <StatusBadge tone="warning">Consent Pending</StatusBadge>
            )}
            <StatusBadge
              tone={
                profile.face_enrollment_status === 'enrolled'
                  ? 'success'
                  : profile.face_enrollment_status === 'rejected'
                    ? 'danger'
                    : 'neutral'
              }
            >
              Face: {profile.face_enrollment_status.replace('_', ' ')}
            </StatusBadge>
          </div>
        </div>

        <ul className="space-y-1.5 text-xs text-ink-secondary list-disc pl-5">
          <li>
            Your reference photo is processed <strong>locally on the Class Sphere backend</strong>{' '}
            using YOLOv8 Face detection and ArcFace ONNX embedding extraction — student photos are
            never sent to external cloud AI services.
          </li>
          <li>
            Only a 512-dimensional numerical embedding and a private backend reference photo are
            stored to verify your presence automatically when your faculty captures a classroom
            photograph. You do not need to submit a new selfie for each attendance session.
          </li>
          <li>
            <strong>Important limitation:</strong> Automated matching is an academic assistance tool
            only (approximate square-padded crop matching, no anti-spoof/liveness detection) and does
            not claim to prevent all proxy attempts. Uncertain checks go to manual faculty review.
          </li>
          <li>
            Participation is optional: you may opt for the <strong>manual attendance alternative</strong>{' '}
            or withdraw consent at any time to immediately delete your stored reference data.
          </li>
        </ul>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          {!profile.biometric_consent ? (
            <>
              <button
                type="button"
                disabled={isUpdatingConsent}
                onClick={() => void handleConsentChange(true, false)}
                className="btn-primary text-xs"
              >
                <UserCheck className="h-4 w-4" />
                I Consent to Local Face Enrollment
              </button>
              <button
                type="button"
                disabled={isUpdatingConsent}
                onClick={() => void handleConsentChange(false, true)}
                className="btn-secondary text-xs"
              >
                Use Manual Attendance Alternative Instead
              </button>
            </>
          ) : (
            <button
              type="button"
              disabled={isUpdatingConsent}
              onClick={() => void handleConsentChange(false, true)}
              className="inline-flex items-center gap-1.5 rounded-control border border-status-danger/35 bg-status-danger-bg px-3.5 py-2 text-xs font-semibold text-status-danger hover:bg-status-danger/15"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Withdraw Consent &amp; Delete Stored Face Data
            </button>
          )}
        </div>
      </section>

      {actionError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-control border border-status-danger/35 bg-status-danger-bg p-4 text-sm text-status-danger"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {enrollResult && (
        <div className="flex items-start gap-2.5 rounded-control border border-status-success/35 bg-status-success-bg p-4 text-sm text-status-success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <div className="space-y-1">
            <p className="font-semibold">{enrollResult.message}</p>
            <p className="text-xs text-ink-secondary">
              Quality telemetry — Detection conf:{' '}
              {(enrollResult.quality_metrics.confidence * 100).toFixed(1)}%, Face box:{' '}
              {enrollResult.quality_metrics.box_width}×{enrollResult.quality_metrics.box_height}px,
              Sharpness (Laplacian): {enrollResult.quality_metrics.blur_laplacian}
            </p>
          </div>
        </div>
      )}

      {/* Reference Face Upload / Capture */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-lg font-bold text-ink-primary">
            2. One-Time Reference Face Enrollment
          </h2>
          {profile.biometric_consent &&
            profile.face_enrollment_status === 'enrolled' &&
            !showReenrollForm && (
              <button
                type="button"
                onClick={() => setShowReenrollForm(true)}
                className="btn-secondary text-xs"
              >
                Re-Enroll / Update Reference Face
              </button>
            )}
        </div>

        {!profile.biometric_consent ? (
          <p className="text-xs text-ink-secondary">
            Grant biometric consent above to enroll a reference portrait. If you prefer not to
            enroll, your instructor will record attendance manually during class.
          </p>
        ) : profile.face_enrollment_status === 'enrolled' && !showReenrollForm ? (
          <div className="rounded-control border border-status-success/30 bg-status-success-bg p-4 text-xs text-status-success space-y-1">
            <p className="font-semibold flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              Your reference face embedding is securely enrolled.
            </p>
            <p className="text-ink-secondary">
              {profile.face_enrolled_at
                ? `Enrolled on ${new Date(profile.face_enrolled_at).toLocaleString()}. `
                : ''}
              Subsequent attendance sessions verify your presence automatically from your
              instructor&apos;s classroom photograph — no repeated selfie upload is needed unless you
              choose to re-enroll.
            </p>
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2">
            <div className="space-y-3">
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void handleStartCamera()}
                  className="btn-secondary text-xs"
                >
                  <Camera className="h-4 w-4" />
                  Use Webcam
                </button>
                <label className="btn-secondary text-xs cursor-pointer">
                  <Upload className="h-4 w-4" />
                  <span>Upload JPG / PNG</span>
                  <input
                    type="file"
                    accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                    className="sr-only"
                    onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
                  />
                </label>
              </div>

              {cameraActive && (
                <div className="space-y-2 rounded-control border border-border-subtle bg-surface-elevated p-3">
                  <video
                    ref={videoRef}
                    autoPlay
                    playsInline
                    muted
                    className="w-full rounded-md bg-black/80"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={handleCaptureSnapshot}
                      className="btn-primary text-xs"
                    >
                      Capture Portrait
                    </button>
                    <button type="button" onClick={stopCamera} className="btn-ghost text-xs">
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              <button
                type="button"
                disabled={!selectedFile || isUploading}
                onClick={() => void handleUploadReference()}
                className="btn-primary w-full py-2.5 text-sm font-semibold"
              >
                {isUploading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Validating with YOLOv8 &amp; ArcFace...
                  </>
                ) : (
                  'Verify & Save Reference Face'
                )}
              </button>
            </div>

            <div className="flex items-center justify-center rounded-control border border-dashed border-border-strong bg-surface-elevated/45 p-4 min-h-[220px]">
              {previewUrl ? (
                <img
                  src={previewUrl}
                  alt="Selected portrait preview"
                  className="max-h-60 rounded-md object-contain"
                />
              ) : (
                <p className="text-xs text-ink-muted text-center">
                  Select a single-person, sharp, well-lit front-facing photo (no group photos or
                  blur).
                </p>
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
