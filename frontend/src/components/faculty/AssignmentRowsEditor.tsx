import React from 'react';
import { BookOpen, Plus, Trash2 } from 'lucide-react';
import { AcademicStructure, TeacherAssignmentPayload } from '@/types';

export interface AssignmentDraft {
  key: string;
  academic_year_id: string;
  semester_id: string;
  class_id: string;
  section_id: string;
  subject_name: string;
  subject_code: string;
}

export const createEmptyAssignmentDraft = (
  structure: AcademicStructure | null,
  departmentId: number
): AssignmentDraft => {
  const defaultYear =
    structure?.academic_years.find((y) => y.is_current) || structure?.academic_years[0];
  const defaultSem =
    defaultYear?.semesters.find((s) => s.is_current) || defaultYear?.semesters[0];
  const deptClasses = (structure?.classes || []).filter(
    (c) => c.department_id === departmentId
  );
  const preferredClass =
    deptClasses.find(
      (c) => c.code.toUpperCase() === '5B-CSE' || c.name.toUpperCase().includes('5B')
    ) || deptClasses[0];
  const preferredSection =
    preferredClass?.sections.find((s) => s.name.toLowerCase().includes('section b')) ||
    preferredClass?.sections[0];

  return {
    key: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    academic_year_id: defaultYear ? String(defaultYear.id) : '',
    semester_id: defaultSem ? String(defaultSem.id) : '',
    class_id: preferredClass ? String(preferredClass.id) : '',
    section_id: preferredSection ? String(preferredSection.id) : '',
    subject_name: '',
    subject_code: '',
  };
};

export const serializeAssignmentDrafts = (
  drafts: AssignmentDraft[]
): { payloads: TeacherAssignmentPayload[]; error: string | null } => {
  const payloads: TeacherAssignmentPayload[] = [];
  const seen = new Set<string>();

  for (let i = 0; i < drafts.length; i += 1) {
    const row = drafts[i];
    const subjectName = row.subject_name.trim();
    if (!subjectName) {
      return {
        payloads: [],
        error: `Assignment row #${i + 1}: Subject name is required.`,
      };
    }
    if (!row.academic_year_id || !row.semester_id || !row.class_id || !row.section_id) {
      return {
        payloads: [],
        error: `Assignment row #${i + 1}: Academic year, semester, class, and section are required.`,
      };
    }
    const dedupeKey = `${row.academic_year_id}:${row.semester_id}:${row.class_id}:${row.section_id}:${subjectName.toLowerCase()}`;
    if (seen.has(dedupeKey)) {
      return {
        payloads: [],
        error: `Duplicate assignment detected for "${subjectName}" in the same class and section.`,
      };
    }
    seen.add(dedupeKey);

    payloads.push({
      academic_year_id: Number(row.academic_year_id),
      semester_id: Number(row.semester_id),
      class_id: Number(row.class_id),
      section_id: Number(row.section_id),
      subject_name: subjectName,
      subject_code: row.subject_code.trim() || null,
    });
  }

  return { payloads, error: null };
};

interface AssignmentRowsEditorProps {
  structure: AcademicStructure | null;
  departmentId: number;
  rows: AssignmentDraft[];
  onChange: (rows: AssignmentDraft[]) => void;
  title?: string;
}

export const AssignmentRowsEditor: React.FC<AssignmentRowsEditorProps> = ({
  structure,
  departmentId,
  rows,
  onChange,
  title = 'Assigned Classes & Subjects',
}) => {
  const deptClasses = (structure?.classes || []).filter(
    (c) => c.department_id === departmentId
  );

  const handleAddRow = () => {
    onChange([...rows, createEmptyAssignmentDraft(structure, departmentId)]);
  };

  const handleRemoveRow = (key: string) => {
    onChange(rows.filter((r) => r.key !== key));
  };

  const handlePatchRow = (key: string, patch: Partial<AssignmentDraft>) => {
    onChange(rows.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  };

  return (
    <div className="space-y-3 rounded-control border border-border-subtle bg-surface-elevated/45 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-brand-gold-hover" />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-primary">
              {title}
            </p>
            <p className="text-[11px] text-ink-secondary">
              Assign one or multiple department classes and sections (e.g., 5A CSE, 5B CSE, 5C
              CSE) with independent subjects per section.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleAddRow}
          className="btn-secondary min-h-[34px] px-3 py-1.5 text-xs"
        >
          <Plus className="h-3.5 w-3.5" />
          Add Class Assignment
        </button>
      </div>

      {rows.length === 0 ? (
        <p className="rounded-control border border-dashed border-border-strong bg-surface px-3 py-2.5 text-xs text-ink-muted">
          No class assignments added yet. Click &ldquo;Add Class Assignment&rdquo; to assign
          subjects and sections (or assign later).
        </p>
      ) : (
        <div className="space-y-3">
          {rows.map((row, idx) => {
            const selectedYear = structure?.academic_years.find(
              (y) => String(y.id) === row.academic_year_id
            );
            const semesters = selectedYear?.semesters || [];
            const selectedClass = deptClasses.find((c) => String(c.id) === row.class_id);
            const sections = selectedClass?.sections || [];

            return (
              <div
                key={row.key}
                className="rounded-control border border-border-subtle bg-surface p-3 space-y-2.5"
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    Assignment #{idx + 1}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleRemoveRow(row.key)}
                    className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium text-status-danger hover:bg-status-danger-bg transition-colors"
                    aria-label={`Remove assignment ${idx + 1}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Remove
                  </button>
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  <div>
                    <label className="label-text text-[11px]">Academic Year *</label>
                    <select
                      value={row.academic_year_id}
                      onChange={(e) => {
                        const yrId = e.target.value;
                        const yr = structure?.academic_years.find((y) => String(y.id) === yrId);
                        const firstSem =
                          yr?.semesters.find((s) => s.is_current) || yr?.semesters[0];
                        handlePatchRow(row.key, {
                          academic_year_id: yrId,
                          semester_id: firstSem ? String(firstSem.id) : '',
                        });
                      }}
                      className="select-control min-h-[38px] py-1.5 text-xs"
                    >
                      {(structure?.academic_years || []).map((yr) => (
                        <option key={yr.id} value={yr.id}>
                          {yr.label} {yr.is_current ? '(Current)' : ''}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="label-text text-[11px]">Semester *</label>
                    <select
                      value={row.semester_id}
                      onChange={(e) => handlePatchRow(row.key, { semester_id: e.target.value })}
                      className="select-control min-h-[38px] py-1.5 text-xs"
                    >
                      {semesters.length === 0 ? (
                        <option value="">No semesters</option>
                      ) : (
                        semesters.map((sem) => (
                          <option key={sem.id} value={sem.id}>
                            {sem.name}
                          </option>
                        ))
                      )}
                    </select>
                  </div>

                  <div>
                    <label className="label-text text-[11px]">Class *</label>
                    <select
                      value={row.class_id}
                      onChange={(e) => {
                        const clsId = e.target.value;
                        const cls = deptClasses.find((c) => String(c.id) === clsId);
                        const firstSec = cls?.sections[0];
                        handlePatchRow(row.key, {
                          class_id: clsId,
                          section_id: firstSec ? String(firstSec.id) : '',
                        });
                      }}
                      className="select-control min-h-[38px] py-1.5 text-xs"
                    >
                      {deptClasses.length === 0 ? (
                        <option value="">No classes in department</option>
                      ) : (
                        deptClasses.map((cls) => (
                          <option key={cls.id} value={cls.id}>
                            {cls.name} ({cls.code})
                          </option>
                        ))
                      )}
                    </select>
                  </div>

                  <div>
                    <label className="label-text text-[11px]">Section *</label>
                    <select
                      value={row.section_id}
                      onChange={(e) => handlePatchRow(row.key, { section_id: e.target.value })}
                      className="select-control min-h-[38px] py-1.5 text-xs"
                    >
                      {sections.length === 0 ? (
                        <option value="">No sections</option>
                      ) : (
                        sections.map((sec) => (
                          <option key={sec.id} value={sec.id}>
                            {sec.name}
                          </option>
                        ))
                      )}
                    </select>
                  </div>

                  <div>
                    <label className="label-text text-[11px]">Subject Name *</label>
                    <input
                      type="text"
                      maxLength={150}
                      placeholder="e.g., Distributed Systems"
                      value={row.subject_name}
                      onChange={(e) =>
                        handlePatchRow(row.key, { subject_name: e.target.value })
                      }
                      className="input-control min-h-[38px] py-1.5 text-xs"
                    />
                  </div>

                  <div>
                    <label className="label-text text-[11px]">Subject Code</label>
                    <input
                      type="text"
                      maxLength={30}
                      placeholder="e.g., 22CS57"
                      value={row.subject_code}
                      onChange={(e) =>
                        handlePatchRow(row.key, { subject_code: e.target.value })
                      }
                      className="input-control min-h-[38px] py-1.5 text-xs"
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
