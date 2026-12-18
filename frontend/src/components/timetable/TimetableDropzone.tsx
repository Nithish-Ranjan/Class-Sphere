import React, { useEffect, useRef, useState } from 'react';
import { FileText, Image as ImageIcon, RefreshCw, Trash2, UploadCloud } from 'lucide-react';

const MAX_SIZE_MB = 10;
const MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024;
const ALLOWED_EXTENSIONS = new Set(['jpg', 'jpeg', 'png', 'pdf']);
const ALLOWED_MIME_TYPES = new Set([
  'image/jpeg',
  'image/png',
  'application/pdf',
]);

interface TimetableDropzoneProps {
  selectedFile: File | null;
  onFileChange: (file: File | null) => void;
  validationError: string | null;
  onValidationError: (message: string | null) => void;
  disabled?: boolean;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const TimetableDropzone: React.FC<TimetableDropzoneProps> = ({
  selectedFile,
  onFileChange,
  validationError,
  onValidationError,
  disabled = false,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [selectedFile]);

  const validateAndSelect = (file: File | undefined | null) => {
    if (!file) return;

    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!ALLOWED_EXTENSIONS.has(ext)) {
      onValidationError(
        `Unsupported file format ".${ext || 'unknown'}". Please choose a JPG, JPEG, PNG, or PDF file.`
      );
      return;
    }

    if (file.type && !ALLOWED_MIME_TYPES.has(file.type.toLowerCase())) {
      onValidationError(
        'The selected file MIME type is not permitted. Only JPG, JPEG, PNG, and PDF files are supported.'
      );
      return;
    }

    if (file.size === 0) {
      onValidationError('The selected file is empty (0 bytes).');
      return;
    }

    if (file.size > MAX_SIZE_BYTES) {
      onValidationError(
        `File size (${formatFileSize(file.size)}) exceeds the ${MAX_SIZE_MB} MB limit.`
      );
      return;
    }

    onValidationError(null);
    onFileChange(file);
  };

  const handleInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    validateAndSelect(file);
    event.target.value = '';
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    const file = event.dataTransfer.files?.[0];
    validateAndSelect(file);
  };

  const handleRemove = () => {
    onValidationError(null);
    onFileChange(null);
  };

  const isPdf =
    selectedFile?.type === 'application/pdf' ||
    selectedFile?.name.toLowerCase().endsWith('.pdf');

  return (
    <div className="space-y-3">
      <input
        ref={inputRef}
        id="timetable-file-input"
        type="file"
        accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
        onChange={handleInputChange}
        disabled={disabled}
        className="sr-only"
      />

      {!selectedFile ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`rounded-card border-2 border-dashed p-8 text-center transition-all ${
            isDragging
              ? 'border-brand-gold bg-brand-soft/60'
              : 'border-border-strong bg-surface-elevated/45 hover:border-brand-gold/70 hover:bg-surface-elevated/80'
          }`}
        >
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand-soft text-brand-gold-hover">
            <UploadCloud className="h-6 w-6" />
          </div>
          <p className="mt-3 text-sm font-semibold text-ink-primary">
            Drag and drop your timetable file here
          </p>
          <p className="mt-1 text-xs text-ink-secondary">
            Supports JPG, JPEG, PNG, and PDF up to {MAX_SIZE_MB} MB
          </p>
          <div className="mt-4">
            <button
              type="button"
              disabled={disabled}
              onClick={() => inputRef.current?.click()}
              className="btn-secondary text-xs"
            >
              Browse Files
            </button>
          </div>
        </div>
      ) : (
        <div className="rounded-card border border-border-subtle bg-surface-elevated/50 p-4 space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-soft text-brand-gold-hover">
                {isPdf ? (
                  <FileText className="h-5 w-5" />
                ) : (
                  <ImageIcon className="h-5 w-5" />
                )}
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-ink-primary">
                  {selectedFile.name}
                </p>
                <p className="text-xs text-ink-secondary">
                  {formatFileSize(selectedFile.size)} •{' '}
                  {isPdf ? 'PDF Document' : 'Image Preview Ready'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                disabled={disabled}
                onClick={() => inputRef.current?.click()}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Replace
              </button>
              <button
                type="button"
                disabled={disabled}
                onClick={handleRemove}
                className="inline-flex items-center gap-1.5 rounded-control border border-status-danger/30 bg-status-danger-bg px-3 py-1.5 text-xs font-semibold text-status-danger hover:bg-status-danger/15 disabled:opacity-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Remove
              </button>
            </div>
          </div>

          {previewUrl && (
            <div className="overflow-hidden rounded-control border border-border-subtle bg-surface">
              {isPdf ? (
                <iframe
                  title={`Preview of ${selectedFile.name}`}
                  src={previewUrl}
                  className="h-72 w-full"
                />
              ) : (
                <img
                  src={previewUrl}
                  alt={`Preview of ${selectedFile.name}`}
                  className="mx-auto max-h-80 w-auto object-contain p-2"
                />
              )}
            </div>
          )}
        </div>
      )}

      {validationError && (
        <div
          role="alert"
          className="rounded-control border border-status-danger/30 bg-status-danger-bg px-3.5 py-2.5 text-xs font-medium text-status-danger"
        >
          {validationError}
        </div>
      )}
    </div>
  );
};
