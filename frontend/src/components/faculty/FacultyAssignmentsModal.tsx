import React, { useEffect, useState } from 'react';
import { BookOpen, Loader2, X } from 'lucide-react';
import {
  AssignmentDraft,
  AssignmentRowsEditor,
  createEmptyAssignmentDraft,
  serializeAssignmentDrafts,
} from '@/components/faculty/AssignmentRowsEditor';
import { extractApiErrorMessage } from '@/services/api';
import { facultyService } from '@/services/facultyService';
import { AcademicStructure, Teacher } from '@/types';

interface FacultyAssignmentsModalProps {
  teacher: Teacher | null;
  structure: AcademicStructure | null;
  onClose: () => void;
  onSaved: (updated: Teacher) => void;
}

export const FacultyAssignmentsModal: React.FC<FacultyAssignmentsModalProps> = ({
  teacher,
  structure,
  onClose,
  onSaved,
}) => {
  const [rows, setRows] = useState<AssignmentDraft[]>([]);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!teacher) return;
    setError(null);
    if (teacher.assignments.length > 0) {
      setRows(
        teacher.assignments.map((a) => ({
          key: `existing-${a.id}`,
          academic_year_id: String(a.academic_year_id),
          semester_id: String(a.semester_id),
          class_id: String(a.class_id),
          section_id: String(a.section_id),
          subject_name: a.subject_name,
          subject_code: a.subject_code || '',
        }))
      );
    } else {
      setRows([createEmptyAssignmentDraft(structure, teacher.department_id)]);
    }
  }, [teacher, structure]);

  if (!teacher) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const { payloads, error: validationError } = serializeAssignmentDrafts(rows);
    if (validationError) {
      setError(validationError);
      return;
    }

    setIsSaving(true);
    try {
      const updated = await facultyService.updateAssignments(teacher.id, payloads);
      onSaved(updated);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to update faculty assignments.'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink-primary/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="faculty-assignments-modal-title"
    >
      <div className="card-elevated flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden bg-surface">
        <div className="flex items-start justify-between gap-4 border-b border-border-subtle px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
              <BookOpen className="h-5 w-5" />
            </div>
            <div>
              <h2
                id="faculty-assignments-modal-title"
                className="font-display text-xl font-bold text-ink-primary"
              >
                Assign Subjects &amp; Classes
              </h2>
              <p className="text-xs text-ink-secondary">
                {teacher.full_name} ({teacher.teacher_code}) • {teacher.department_name}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="btn-ghost min-h-[36px] px-2 py-1"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {error && (
            <div
              role="alert"
              className="rounded-control border border-status-danger/30 bg-status-danger-bg px-4 py-3 text-xs font-medium text-status-danger"
            >
              {error}
            </div>
          )}

          <AssignmentRowsEditor
            structure={structure}
            departmentId={teacher.department_id}
            rows={rows}
            onChange={setRows}
            title="Class, Section & Subject Allocations"
          />

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-border-subtle pt-4">
            <button type="button" onClick={onClose} className="btn-ghost">
              Cancel
            </button>
            <button type="submit" disabled={isSaving} className="btn-primary px-5">
              {isSaving ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Saving Assignments...
                </>
              ) : (
                'Save Assignments'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
