export type UserRole = 'hod' | 'teacher' | 'student';

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  department_id: number | null;
  department_name: string | null;
  department_code: string | null;
  is_active: boolean;
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: UserProfile;
}

export interface ActivityItem {
  id: number;
  action: string;
  entity_type: string;
  entity_id: number | null;
  summary: string;
  actor_name: string | null;
  created_at: string;
}

export interface TimetableStatusOverview {
  published_timetables: number;
  total_class_sections: number;
  total_versions_published: number;
  latest_published_at: string | null;
  status_label: string;
}

export interface DashboardOverview {
  hod_name: string;
  department_name: string;
  department_code: string;
  current_academic_year: string;
  current_semester: string;
  total_teachers: number;
  total_classes: number;
  total_sections: number;
  timetable_status: TimetableStatusOverview;
  recent_activity: ActivityItem[];
}

export interface Department {
  id: number;
  name: string;
  code: string;
}

export interface Semester {
  id: number;
  academic_year_id: number;
  name: string;
  term_number: number;
  is_current: boolean;
}

export interface AcademicYear {
  id: number;
  label: string;
  is_current: boolean;
  start_date: string | null;
  end_date: string | null;
  semesters: Semester[];
}

export interface SectionItem {
  id: number;
  class_id: number;
  name: string;
  capacity: number;
}

export interface AcademicClass {
  id: number;
  department_id: number;
  name: string;
  code: string;
  year_level: number;
  department_name: string | null;
  sections: SectionItem[];
}

export interface AcademicStructure {
  departments: Department[];
  academic_years: AcademicYear[];
  semesters: Semester[];
  classes: AcademicClass[];
  sections: SectionItem[];
}

export interface TeacherAssignment {
  id: number;
  academic_year_id: number;
  academic_year_label: string;
  semester_id: number;
  semester_name: string;
  class_id: number;
  class_name: string;
  class_code: string;
  section_id: number;
  section_name: string;
  subject_name: string;
  subject_code: string | null;
}

export interface TeacherAssignmentPayload {
  academic_year_id: number;
  semester_id?: number;
  class_id: number;
  section_id: number;
  subject_name: string;
  subject_code?: string | null;
}

export interface Teacher {
  id: number;
  teacher_code: string;
  full_name: string;
  email: string;
  phone_number: string | null;
  department_id: number;
  department_name: string;
  department_code: string;
  designation: string;
  specialization: string | null;
  is_active: boolean;
  has_portal_account?: boolean;
  created_at?: string | null;
  attendance_sessions_count?: number;
  assignments: TeacherAssignment[];
}

export interface FacultyCreatePayload {
  full_name: string;
  teacher_code: string;
  email: string;
  phone_number?: string | null;
  department_id: number;
  designation: string;
  specialization?: string | null;
  password: string;
  is_active?: boolean;
  assignments: TeacherAssignmentPayload[];
}

export interface FacultyUpdatePayload {
  full_name?: string;
  teacher_code?: string;
  email?: string;
  phone_number?: string | null;
  department_id?: number;
  designation?: string;
  specialization?: string | null;
}

export interface FacultyListResponse {
  items: Teacher[];
  total: number;
}

export interface RecipientTeacher {
  teacher_id: number;
  teacher_code: string;
  full_name: string;
  email: string;
  designation: string;
  subjects: string[];
}

export interface RecipientDetectionResponse {
  academic_year_id: number;
  academic_year_label: string;
  semester_id: number;
  semester_name: string;
  department_id: number;
  department_name: string;
  class_id: number;
  class_name: string;
  section_id: number;
  section_name: string;
  recipient_count: number;
  recipients: RecipientTeacher[];
}

export interface TimetableRecipientRecord {
  teacher_id: number;
  teacher_code: string;
  full_name: string;
  email: string;
  delivery_status: string;
  notified_at: string;
}

export type ConfidenceStatus = 'certain' | 'uncertain' | 'manual';
export type VerificationStatus = 'verified' | 'needs_correction' | 'blocked';
export type ActivityType =
  | 'lecture'
  | 'lab'
  | 'tutorial'
  | 'activity'
  | 'proctoring'
  | 'other';

export interface SubjectStaffMappingItem {
  subject_code: string | null;
  subject_name: string;
  staff_name: string;
  matched_teacher_id: number | null;
  matched_teacher_name: string | null;
  match_status:
    | 'matched_assigned'
    | 'matched_unassigned'
    | 'external_or_unlinked'
    | 'missing';
  confirmed: boolean;
}

export interface TimetableEntry {
  id?: number;
  sort_order: number;
  day_of_week: string;
  period_number: number | null;
  period_range?: string | null;
  start_time: string;
  end_time: string;
  subject_name: string;
  subject_code: string | null;
  teacher_name: string;
  teacher_id?: number | null;
  batch?: string | null;
  room: string | null;
  session_group?: string | null;
  activity_type?: ActivityType;
  room_confirmed?: boolean;
  notes: string | null;
  confidence_status: ConfidenceStatus;
  needs_manual_review: boolean;
  review_reason: string | null;
  row_issues?: string[];
}

export interface ValidationIssue {
  code: string;
  severity: 'critical' | 'warning' | 'missing_info';
  category: string;
  message: string;
  row_indices: number[];
}

export interface VerificationReport {
  total_entries: number;
  successfully_extracted_entries: number;
  entries_requiring_review: number;
  critical_conflicts: ValidationIssue[];
  warnings: ValidationIssue[];
  missing_information: ValidationIssue[];
  verification_status: VerificationStatus;
  can_publish: boolean;
  summary: string;
  checked_at: string;
}

export interface ExtractionMetadata {
  model: string;
  detected_title: string | null;
  detected_department: string | null;
  detected_class_section: string | null;
  header_classroom?: string | null;
  batches_detected?: string[];
  subject_staff_mappings?: SubjectStaffMappingItem[];
  extraction_notes: string | null;
  unreadable_regions: string[];
}

export interface TimetableExtractionResponse {
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  extraction_metadata: ExtractionMetadata;
  entries: TimetableEntry[];
  verification_report: VerificationReport;
}

export type ExtractionJobState =
  | 'pending'
  | 'preprocessing'
  | 'extracting'
  | 'validating'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface ExtractionJobResponse {
  job_id: string;
  status: ExtractionJobState;
  status_message: string;
  file_name: string;
  attempts: number;
  model_used: string | null;
  failure_category: string | null;
  error_detail: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  result: TimetableExtractionResponse | null;
}

export interface TimetableValidationResponse {
  entries: TimetableEntry[];
  subject_staff_mappings?: SubjectStaffMappingItem[];
  verification_report: VerificationReport;
}

export interface TimetableVersion {
  id: number;
  timetable_id: number;
  version_number: number;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  file_checksum: string;
  notes: string | null;
  publication_status: string;
  is_latest: boolean;
  verification_status: VerificationStatus;
  hod_approved: boolean;
  verified_at: string | null;
  extraction_metadata: ExtractionMetadata | null;
  verification_report: VerificationReport | null;
  published_by_name: string;
  published_at: string;
  file_url: string;
  recipient_count: number;
  recipients: TimetableRecipientRecord[];
  entries: TimetableEntry[];
}

export interface TimetableSummary {
  id: number;
  academic_year_id: number;
  academic_year_label: string;
  semester_id: number;
  semester_name: string;
  department_id: number;
  department_name: string;
  department_code: string;
  class_id: number;
  class_name: string;
  section_id: number;
  section_name: string;
  status: string;
  latest_version_number: number;
  latest_published_at: string;
  latest_file_name: string;
  latest_mime_type: string;
  latest_file_url: string;
  latest_verification_status: VerificationStatus;
  latest_recipient_count: number;
  versions: TimetableVersion[];
}

export interface TimetablePublishResponse {
  message: string;
  timetable: TimetableSummary;
  published_version: TimetableVersion;
  recipient_count: number;
}

export interface StudentProfile {
  id: number;
  user_id: number;
  student_code: string;
  full_name: string;
  email: string;
  department_id: number;
  department_name: string;
  department_code: string;
  academic_year_id: number;
  academic_year_label: string;
  class_id: number | null;
  class_name: string | null;
  class_code: string | null;
  section_id: number | null;
  section_name: string | null;
  batch: string | null;
  biometric_consent: boolean;
  consent_granted_at: string | null;
  consent_withdrawn_at: string | null;
  manual_attendance_only: boolean;
  face_enrollment_status: 'not_enrolled' | 'enrolled' | 'withdrawn' | 'rejected' | string;
  face_enrolled_at: string | null;
  preprocessing_version: string | null;
  attendance_records_count?: number;
  is_active: boolean;
  created_at: string;
}

export interface StudentReassignPayload {
  academic_year_id?: number;
  class_id: number;
  section_id: number;
  batch?: string | null;
}

export interface StudentUpdatePayload {
  full_name?: string;
  student_code?: string;
  email?: string;
  batch?: string | null;
  manual_attendance_only?: boolean;
}

export interface StudentManagementActionResponse {
  message: string;
  student: StudentProfile;
}

export interface StudentDeleteResponse {
  deleted_student_id: number;
  message: string;
  anonymized_attendance_records: number;
}

export interface StudentCreatePayload {
  student_code: string;
  full_name: string;
  email: string;
  password: string;
  academic_year_id: number;
  department_id: number;
  class_id: number;
  section_id: number;
  batch?: string | null;
  manual_attendance_only?: boolean;
}

export interface StudentListResponse {
  items: StudentProfile[];
  total: number;
}

export interface FaceQualityMetrics {
  confidence: number;
  box_width: number;
  box_height: number;
  blur_laplacian: number;
  brightness_mean: number;
  clipped_ratio: number;
}

export interface FaceEnrollmentResponse {
  student: StudentProfile;
  detected_face_count: number;
  quality_metrics: FaceQualityMetrics;
  message: string;
}

export interface FacultyTimetableSlot {
  entry_id: number;
  timetable_id: number;
  timetable_version_id: number;
  academic_year_id: number;
  academic_year_label: string;
  semester_id: number;
  semester_name: string;
  class_id: number;
  class_name: string;
  class_code: string;
  section_id: number;
  section_name: string;
  day_of_week: string;
  period_number: number | null;
  period_range: string | null;
  start_time: string;
  end_time: string;
  subject_name: string;
  subject_code: string | null;
  batch: string | null;
  room: string | null;
  activity_type: string;
  is_today: boolean;
}

export interface FacultyAssignmentSummary {
  assignment_id: number;
  academic_year_id: number;
  academic_year_label: string;
  semester_id: number;
  semester_name: string;
  class_id: number;
  class_name: string;
  class_code: string;
  section_id: number;
  section_name: string;
  subject_name: string;
  subject_code: string | null;
  student_count: number;
}

export interface FacultyTimetableResponse {
  teacher_id: number;
  teacher_name: string;
  teacher_code: string;
  department_name: string;
  slots: FacultyTimetableSlot[];
  assignments: FacultyAssignmentSummary[];
  configuration_message: string | null;
}

export interface FacultyAttendanceSummary {
  sessions_today: number;
  open_sessions: number;
  closed_sessions: number;
  present_count: number;
  not_sure_count: number;
  absent_count: number;
}

export interface FacultyPendingSession {
  session_id: number;
  subject_name: string;
  class_name: string;
  section_name: string;
  status: string;
  not_sure_count: number;
}

export interface FacultyDashboardResponse {
  teacher_id: number;
  teacher_name: string;
  teacher_code: string;
  designation: string;
  department_name: string;
  department_code: string;
  today_day: string;
  today_date: string;
  todays_classes: FacultyTimetableSlot[];
  next_scheduled_class: FacultyTimetableSlot | null;
  todays_attendance_summary: FacultyAttendanceSummary;
  pending_attendance_sessions: FacultyPendingSession[];
  important_notifications_count: number;
  unresolved_sos_count: number;
  assigned_subjects_count: number;
  configuration_message: string | null;
}

export interface AttendanceRecord {
  id: number;
  session_id: number;
  student_id: number | null;
  student_code: string;
  student_name: string;
  batch: string | null;
  manual_attendance_only: boolean;
  face_enrollment_status: string;
  subject_name: string;
  submitted_at: string | null;
  selfie_verification_status: string;
  selfie_similarity: number | null;
  classroom_verification_status: string;
  classroom_similarity_ref: number | null;
  classroom_similarity_selfie: number | null;
  calibrated_confidence_pct?: number | null;
  classroom_face_index: number | null;
  final_status: 'pending' | 'present' | 'not_sure' | 'absent' | string;
  manual_review_required: boolean;
  decision_notes: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  correction_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface AttendanceSession {
  id: number;
  faculty_id: number;
  faculty_name: string;
  academic_year_id: number;
  academic_year_label: string;
  semester_id: number;
  semester_name: string;
  class_id: number;
  class_name: string;
  class_code: string;
  section_id: number;
  section_name: string;
  timetable_entry_id: number | null;
  subject_name: string;
  subject_code: string | null;
  batch: string | null;
  session_date: string;
  status: 'open' | 'closed' | string;
  classroom_photo_uploaded: boolean;
  classroom_photo_uploaded_at: string | null;
  classroom_faces_detected: number;
  classroom_usable_faces: number;
  unidentified_faces_count?: number;
  classroom_image_width?: number | null;
  classroom_image_height?: number | null;
  classroom_processing_ms?: number | null;
  classroom_extraction_notes: string | null;
  started_at: string;
  closed_at: string | null;
  total_students: number;
  submitted_count: number;
  present_count: number;
  not_sure_count: number;
  absent_count: number;
  pending_count: number;
}

export interface DetectedFaceOverlay {
  face_index: number;
  bbox_xyxy: [number, number, number, number] | number[];
  status: 'verified' | 'uncertain' | 'unidentified';
  label: string;
  matched_student_id: number | null;
  matched_student_code: string | null;
  matched_student_name: string | null;
  matched_batch: string | null;
  attendance_record_id: number | null;
  calibrated_confidence_pct: number | null;
  quality_note: string | null;
}

export interface AttendanceSessionDetail extends AttendanceSession {
  records: AttendanceRecord[];
  detected_faces?: DetectedFaceOverlay[];
}

export interface ClassroomUploadResponse {
  session: AttendanceSessionDetail;
  message: string;
}

export interface StudentAttendanceSession {
  session_id: number;
  subject_name: string;
  subject_code: string | null;
  faculty_name: string;
  class_name: string;
  section_name: string;
  batch: string | null;
  session_date: string;
  status: 'open' | 'closed' | string;
  started_at: string;
  closed_at: string | null;
  classroom_photo_uploaded: boolean;
  my_record: AttendanceRecord | null;
}

export interface StudentSelfieResponse {
  message: string;
  record: AttendanceRecord;
}

export interface SimulatedActivityItem {
  id: number;
  student_id: number;
  student_code: string;
  student_name: string;
  class_id: number;
  class_name: string;
  class_code: string;
  section_id: number;
  section_name: string;
  subject_name: string;
  session_label: string;
  activity_category: string;
  activity_summary: string;
  duration_minutes?: number | null;
  event_count?: number;
  recorded_at: string;
  is_simulated: boolean;
  data_source: string;
}

export interface SimulatedActivityListResponse {
  is_simulated_demo: boolean;
  notice: string;
  items: SimulatedActivityItem[];
  total: number;
}

export interface CategoryCountItem {
  category: string;
  count: number;
  percentage: number | null;
}

export interface GroupActivityBreakdown {
  group_key: string;
  label: string;
  sublabel: string | null;
  total_events: number;
  category_counts: Record<string, number>;
  attentive_share_pct: number | null;
}

export interface ActivityComparisonResponse {
  is_simulated_demo: boolean;
  notice: string;
  date_from: string | null;
  date_to: string | null;
  total_records: number;
  insufficient_data_for_percentages: boolean;
  category_distribution: CategoryCountItem[];
  by_student: GroupActivityBreakdown[];
  by_class_section: GroupActivityBreakdown[];
  by_session: GroupActivityBreakdown[];
  by_date?: GroupActivityBreakdown[];
}

export interface ClassLogNote {
  id: number;
  attendance_session_id: number | null;
  timetable_entry_id: number | null;
  class_id: number;
  section_id: number;
  subject_name: string;
  log_date: string;
  note_text: string;
  created_by_name: string;
  updated_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface ClassLogEntry {
  log_key: string;
  log_date: string;
  subject_name: string;
  subject_code: string | null;
  class_id: number;
  class_name: string;
  class_code: string;
  section_id: number;
  section_name: string;
  batch: string | null;
  faculty_name: string;
  scheduled_info: string | null;
  attendance_session_id: number | null;
  session_status: 'completed' | 'pending_review' | 'open' | 'note_only' | string;
  total_students: number;
  present_count: number;
  absent_count: number;
  manual_review_count: number;
  pending_count: number;
  notes: ClassLogNote[];
}

export interface ClassLogListResponse {
  items: ClassLogEntry[];
  total: number;
}

export interface NotificationItem {
  id: number;
  recipient_user_id: number;
  sender_user_id: number | null;
  sender_name: string | null;
  notification_type: string;
  title: string;
  message: string;
  related_entity_type: string | null;
  related_incident_id: number | null;
  related_record_id: number | null;
  is_read: boolean;
  read_at: string | null;
  acknowledgement_status: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}

export interface EmergencyContactCandidate {
  user_id: number;
  full_name: string;
  email: string;
  role: string;
}

export interface EmergencyContact {
  id: number;
  department_id: number;
  department_name: string;
  user_id: number;
  full_name: string;
  email: string;
  user_role: string;
  role_label: string;
  is_active: boolean;
  created_at: string;
}

export interface SosIncident {
  id: number;
  sender_user_id: number;
  sender_name: string;
  sender_role: 'student' | 'teacher' | string;
  student_id: number | null;
  student_code: string | null;
  faculty_id: number | null;
  teacher_code: string | null;
  department_id: number;
  department_name: string;
  class_id: number | null;
  class_name: string | null;
  section_id: number | null;
  section_name: string | null;
  assigned_faculty_name: string | null;
  emergency_category: string;
  description: string | null;
  status: 'open' | 'acknowledged' | 'resolved' | string;
  recipient_count: number;
  can_manage: boolean;
  acknowledged_by_name: string | null;
  acknowledged_at: string | null;
  resolved_by_name: string | null;
  resolved_at: string | null;
  resolution_details: string | null;
  created_at: string;
  updated_at: string;
}

export interface SosListResponse {
  items: SosIncident[];
  total: number;
  unresolved_count: number;
}

export interface FacultyProfile {
  teacher_id: number;
  user_id: number;
  teacher_code: string;
  full_name: string;
  email: string;
  phone_number: string | null;
  department_id: number;
  department_name: string;
  department_code: string;
  designation: string;
  specialization: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  assignments: FacultyAssignmentSummary[];
}

export interface StudentTimetableSlot {
  entry_id: number;
  day_of_week: string;
  start_time: string;
  end_time: string;
  subject_name: string;
  subject_code: string | null;
  teacher_name: string;
  room: string | null;
  batch: string | null;
  activity_type: string;
}

export interface StudentAttendanceSummary {
  total_sessions: number;
  present_count: number;
  not_sure_count: number;
  absent_count: number;
  pending_count: number;
}

export interface StudentNotificationSnippet {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface StudentActivityHighlights {
  is_simulated_demo: boolean;
  notice: string;
  total_records: number;
  category_counts: Record<string, number>;
  latest_items: SimulatedActivityItem[];
}

export interface StudentDashboardResponse {
  profile: StudentProfile;
  today_day: string;
  today_date: string;
  todays_timetable: StudentTimetableSlot[];
  attendance_summary: StudentAttendanceSummary;
  recent_notifications: StudentNotificationSnippet[];
  activity_highlights: StudentActivityHighlights;
}

export interface StudentActivityResponse {
  is_simulated_demo: boolean;
  notice: string;
  total: number;
  demo_count: number;
  genuine_count: number;
  category_summary: CategoryCountItem[];
  by_date: GroupActivityBreakdown[];
  by_class: GroupActivityBreakdown[];
  items: SimulatedActivityItem[];
}
