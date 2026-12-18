import React, { useEffect, useState } from 'react';
import { Eye, EyeOff, KeyRound, Loader2, RefreshCw, UserPlus, Users, X } from 'lucide-react';
import {
  AssignmentDraft,
  AssignmentRowsEditor,
  serializeAssignmentDrafts,
} from '@/components/faculty/AssignmentRowsEditor';
import { extractApiErrorMessage } from '@/services/api';
import { facultyService } from '@/services/facultyService';
import { AcademicStructure, Teacher } from '@/types';

const DESIGNATION_SUGGESTIONS = [
  'Assistant Professor',
  'Associate Professor',
  'Professor',
  'Lecturer',
  'Professor & HOD',
];

const generateSecurePassword = (): string => {
  const upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
  const lower = 'abcdefghijkmnopqrstuvwxyz';
  const digits = '23456789';
  const symbols = '!@#$%&*';
  const all = upper + lower + digits + symbols;
  const pick = (pool: string) => {
    const arr = new Uint32Array(1);
    window.crypto.getRandomValues(arr);
    return pool[arr[0] % pool.length];
  };
  const chars = [pick(upper), pick(lower), pick(digits), pick(symbols)];
  for (let i = 0; i < 8; i += 1) {
    chars.push(pick(all));
  }
  for (let i = chars.length - 1; i > 0; i -= 1) {
    const arr = new Uint32Array(1);
    window.crypto.getRandomValues(arr);
    const j = arr[0] % (i + 1);
    [chars[i], chars[j]] = [chars[j], chars[i]];
  }
  return chars.join('');
};

interface FacultyFormModalProps {
  isOpen: boolean;
  mode: 'create' | 'edit';
  teacher: Teacher | null;
  structure: AcademicStructure | null;
  onClose: () => void;
  onSaved: (teacher: Teacher, createdCredentials?: { email: string; password: string }) => void;
}

export const FacultyFormModal: React.FC<FacultyFormModalProps> = ({
  isOpen,
  mode,
  teacher,
  structure,
  onClose,
  onSaved,
}) => {
  const [fullName, setFullName] = useState('');
  const [teacherCode, setTeacherCode] = useState('');
  const [email, setEmail] = useState('');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [designation, setDesignation] = useState('Assistant Professor');
  const [specialization, setSpecialization] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [assignmentRows, setAssignmentRows] = useState<AssignmentDraft[]>([]);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setError(null);
    setShowPassword(false);

    if (mode === 'edit' && teacher) {
      setFullName(teacher.full_name);
      setTeacherCode(teacher.teacher_code);
      setEmail(teacher.email);
      setPhoneNumber(teacher.phone_number || '');
      setDepartmentId(String(teacher.department_id));
      setDesignation(teacher.designation);
      setSpecialization(teacher.specialization || '');
      setPassword('');
      setAssignmentRows([]);
    } else {
      const defaultDept = structure?.departments[0];
      setFullName('');
      setTeacherCode('');
      setEmail('');
      setPhoneNumber('');
      setDepartmentId(defaultDept ? String(defaultDept.id) : '');
      setDesignation('Assistant Professor');
      setSpecialization('');
      setPassword('');
      setAssignmentRows([]);
    }
  }, [isOpen, mode, teacher, structure]);

  if (!isOpen) return null;

  const selectedDeptId = Number(departmentId) || structure?.departments[0]?.id || 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }
    if (teacherCode.trim().length < 2) {
      setError('Faculty ID must be at least 2 characters.');
      return;
    }
    if (!email.trim().includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }
    if (!departmentId) {
      setError('Please select a department.');
      return;
    }
    if (designation.trim().length < 2) {
      setError('Designation must be at least 2 characters.');
      return;
    }

    if (mode === 'create') {
      if (password.length < 8) {
        setError('Initial login password must be at least 8 characters.');
        return;
      }

      const { payloads, error: assignmentError } = serializeAssignmentDrafts(assignmentRows);
      if (assignmentError) {
        setError(assignmentError);
        return;
      }

      setIsSubmitting(true);
      try {
        const created = await facultyService.create({
          full_name: fullName.trim(),
          teacher_code: teacherCode.trim().toUpperCase(),
          email: email.trim().toLowerCase(),
          phone_number: phoneNumber.trim() || null,
          department_id: Number(departmentId),
          designation: designation.trim(),
          specialization: specialization.trim() || null,
          password,
          is_active: true,
          assignments: payloads,
        });
        onSaved(created, { email: created.email, password });
      } catch (err) {
        setError(extractApiErrorMessage(err, 'Unable to add faculty member.'));
      } finally {
        setIsSubmitting(false);
      }
      return;
    }

    if (!teacher) return;
    setIsSubmitting(true);
    try {
      const updated = await facultyService.update(teacher.id, {
        full_name: fullName.trim(),
        teacher_code: teacherCode.trim().toUpperCase(),
        email: email.trim().toLowerCase(),
        phone_number: phoneNumber.trim() || null,
        department_id: Number(departmentId),
        designation: designation.trim(),
        specialization: specialization.trim() || null,
      });
      onSaved(updated);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to update faculty details.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink-primary/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="faculty-form-modal-title"
    >
      <div className="card-elevated flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden bg-surface">
        <div className="flex items-start justify-between gap-4 border-b border-border-subtle px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-soft text-brand-gold-hover">
              {mode === 'create' ? (
                <UserPlus className="h-5 w-5" />
              ) : (
                <Users className="h-5 w-5" />
              )}
            </div>
            <div>
              <h2
                id="faculty-form-modal-title"
                className="font-display text-xl font-bold text-ink-primary"
              >
                {mode === 'create' ? 'Add Faculty Member' : `Edit Faculty — ${teacher?.full_name}`}
              </h2>
              <p className="text-xs text-ink-secondary">
                {mode === 'create'
                  ? 'Register a verified faculty profile, link their Teacher Portal login, and assign classes.'
                  : 'Update faculty profile details and keep their linked Faculty Portal login synchronized.'}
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

        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {error && (
            <div
              role="alert"
              className="rounded-control border border-status-danger/30 bg-status-danger-bg px-4 py-3 text-xs font-medium text-status-danger"
            >
              {error}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="faculty-full-name" className="label-text">
                Full Name *
              </label>
              <input
                id="faculty-full-name"
                type="text"
                required
                minLength={2}
                maxLength={150}
                placeholder="e.g., Dr. Kavitha Rao"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-control"
              />
            </div>

            <div>
              <label htmlFor="faculty-code" className="label-text">
                Faculty ID *
              </label>
              <input
                id="faculty-code"
                type="text"
                required
                minLength={2}
                maxLength={50}
                placeholder="e.g., FAC-CSE-111"
                value={teacherCode}
                onChange={(e) => setTeacherCode(e.target.value)}
                className="input-control font-mono"
              />
            </div>

            <div>
              <label htmlFor="faculty-email" className="label-text">
                Email Address *
              </label>
              <input
                id="faculty-email"
                type="email"
                required
                maxLength={255}
                placeholder="e.g., kavitha.rao@classsphere.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-control"
              />
            </div>

            <div>
              <label htmlFor="faculty-phone" className="label-text">
                Phone Number
              </label>
              <input
                id="faculty-phone"
                type="tel"
                maxLength={30}
                placeholder="e.g., +91 98765 43210"
                value={phoneNumber}
                onChange={(e) => setPhoneNumber(e.target.value)}
                className="input-control"
              />
            </div>

            <div>
              <label htmlFor="faculty-department" className="label-text">
                Department *
              </label>
              <select
                id="faculty-department"
                required
                value={departmentId}
                onChange={(e) => {
                  const nextDept = e.target.value;
                  setDepartmentId(nextDept);
                  if (mode === 'create' && assignmentRows.length > 0) {
                    setAssignmentRows([]);
                  }
                }}
                className="select-control"
              >
                {(structure?.departments || []).map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.name} ({dept.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="faculty-designation" className="label-text">
                Designation *
              </label>
              <input
                id="faculty-designation"
                type="text"
                required
                minLength={2}
                maxLength={100}
                list="faculty-designation-list"
                placeholder="e.g., Assistant Professor"
                value={designation}
                onChange={(e) => setDesignation(e.target.value)}
                className="input-control"
              />
              <datalist id="faculty-designation-list">
                {DESIGNATION_SUGGESTIONS.map((item) => (
                  <option key={item} value={item} />
                ))}
              </datalist>
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="faculty-specialization" className="label-text">
                Subject Specialization
              </label>
              <input
                id="faculty-specialization"
                type="text"
                maxLength={150}
                placeholder="e.g., Distributed Systems & Cloud Computing"
                value={specialization}
                onChange={(e) => setSpecialization(e.target.value)}
                className="input-control"
              />
            </div>
          </div>

          {mode === 'create' && (
            <>
              <div className="rounded-control border border-brand-gold/25 bg-brand-soft/30 p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <label
                    htmlFor="faculty-initial-password"
                    className="label-text mb-0 flex items-center gap-1.5"
                  >
                    <KeyRound className="h-3.5 w-3.5 text-brand-gold-hover" />
                    Initial Login Credentials (Teacher Role) *
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setPassword(generateSecurePassword());
                      setShowPassword(true);
                    }}
                    className="btn-secondary min-h-[32px] px-2.5 py-1 text-xs"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Generate Secure Password
                  </button>
                </div>

                <div className="relative">
                  <input
                    id="faculty-initial-password"
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={8}
                    maxLength={256}
                    placeholder="Minimum 8 characters (stored with Argon2id hashing)"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="input-control pr-10 font-mono"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-muted hover:text-ink-primary"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
                <p className="text-[11px] text-ink-secondary">
                  Creates an active Faculty Portal login account with the{' '}
                  <span className="font-mono font-semibold text-ink-primary">teacher</span> role.
                </p>
              </div>

              <AssignmentRowsEditor
                structure={structure}
                departmentId={selectedDeptId}
                rows={assignmentRows}
                onChange={setAssignmentRows}
                title="Assigned Classes & Subjects (Optional)"
              />
            </>
          )}

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-border-subtle pt-4">
            <button type="button" onClick={onClose} className="btn-ghost">
              Cancel
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-5">
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Saving...
                </>
              ) : mode === 'create' ? (
                'Save Faculty Member'
              ) : (
                'Save Changes'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
