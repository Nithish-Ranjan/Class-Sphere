import { apiClient } from '@/services/api';
import {
  ActivityComparisonResponse,
  ClassLogListResponse,
  ClassLogNote,
  FacultyAssignmentSummary,
  FacultyDashboardResponse,
  FacultyProfile,
  FacultyTimetableResponse,
  SimulatedActivityListResponse,
} from '@/types';

export const facultyPortalService = {
  async getDashboard(): Promise<FacultyDashboardResponse> {
    const response = await apiClient.get<FacultyDashboardResponse>('/faculty-portal/dashboard');
    return response.data;
  },

  async getTimetable(): Promise<FacultyTimetableResponse> {
    const response = await apiClient.get<FacultyTimetableResponse>('/faculty-portal/timetable');
    return response.data;
  },

  async getAssignments(): Promise<FacultyAssignmentSummary[]> {
    const response = await apiClient.get<FacultyAssignmentSummary[]>(
      '/faculty-portal/assignments'
    );
    return response.data;
  },

  async listDemoActivity(params?: {
    class_id?: number;
    section_id?: number;
    student_id?: number;
    category?: string;
    date_from?: string;
    date_to?: string;
  }): Promise<SimulatedActivityListResponse> {
    const response = await apiClient.get<SimulatedActivityListResponse>(
      '/faculty-portal/demo-activity',
      { params }
    );
    return response.data;
  },

  async generateDemoActivity(): Promise<{
    created_count: number;
    message: string;
    is_simulated_demo: boolean;
  }> {
    const response = await apiClient.post('/faculty-portal/demo-activity/generate');
    return response.data;
  },

  async clearDemoActivity(): Promise<{ deleted: number }> {
    const response = await apiClient.delete('/faculty-portal/demo-activity');
    return response.data;
  },

  async getActivityComparison(params?: {
    class_id?: number;
    section_id?: number;
    category?: string;
    date_from?: string;
    date_to?: string;
  }): Promise<ActivityComparisonResponse> {
    const response = await apiClient.get<ActivityComparisonResponse>(
      '/faculty-portal/activity-comparison',
      { params }
    );
    return response.data;
  },

  async listClassLog(params?: {
    class_id?: number;
    section_id?: number;
    session_status?: string;
  }): Promise<ClassLogListResponse> {
    const response = await apiClient.get<ClassLogListResponse>(
      '/faculty-portal/class-log',
      { params }
    );
    return response.data;
  },

  async createClassLogNote(payload: {
    attendance_session_id?: number;
    assignment_id?: number;
    timetable_entry_id?: number;
    log_date?: string;
    note_text: string;
  }): Promise<ClassLogNote> {
    const response = await apiClient.post<ClassLogNote>(
      '/faculty-portal/class-log/notes',
      payload
    );
    return response.data;
  },

  async updateClassLogNote(noteId: number, noteText: string): Promise<ClassLogNote> {
    const response = await apiClient.patch<ClassLogNote>(
      `/faculty-portal/class-log/notes/${noteId}`,
      { note_text: noteText }
    );
    return response.data;
  },

  async getProfile(): Promise<FacultyProfile> {
    const response = await apiClient.get<FacultyProfile>('/faculty-portal/profile');
    return response.data;
  },

  async updateProfile(payload: {
    full_name?: string;
    specialization?: string;
    current_password?: string;
    new_password?: string;
  }): Promise<FacultyProfile> {
    const response = await apiClient.patch<FacultyProfile>('/faculty-portal/profile', payload);
    return response.data;
  },
};
