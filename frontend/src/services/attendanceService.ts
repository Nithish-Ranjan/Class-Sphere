import { apiClient } from '@/services/api';
import {
  AttendanceRecord,
  AttendanceSession,
  AttendanceSessionDetail,
  ClassroomUploadResponse,
  StudentAttendanceSession,
  StudentSelfieResponse,
} from '@/types';

export const attendanceService = {
  async startSession(payload: {
    timetable_entry_id?: number;
    assignment_id?: number;
    session_date?: string;
  }): Promise<AttendanceSessionDetail> {
    const response = await apiClient.post<AttendanceSessionDetail>(
      '/attendance/sessions',
      payload
    );
    return response.data;
  },

  async listFacultySessions(): Promise<AttendanceSession[]> {
    const response = await apiClient.get<AttendanceSession[]>('/attendance/sessions');
    return response.data;
  },

  async getSessionDetail(sessionId: number): Promise<AttendanceSessionDetail> {
    const response = await apiClient.get<AttendanceSessionDetail>(
      `/attendance/sessions/${sessionId}`
    );
    return response.data;
  },

  async uploadClassroomPhoto(sessionId: number, file: File): Promise<ClassroomUploadResponse> {
    const formData = new FormData();
    formData.append('file', file);
    const response = await apiClient.post<ClassroomUploadResponse>(
      `/attendance/sessions/${sessionId}/classroom-photo`,
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 90000,
      }
    );
    return response.data;
  },

  async fetchClassroomPhotoBlobUrl(sessionId: number): Promise<string> {
    const response = await apiClient.get<Blob>(
      `/attendance/sessions/${sessionId}/classroom-photo`,
      { responseType: 'blob' }
    );
    return URL.createObjectURL(response.data);
  },

  async closeSession(sessionId: number): Promise<AttendanceSessionDetail> {
    const response = await apiClient.post<AttendanceSessionDetail>(
      `/attendance/sessions/${sessionId}/close`
    );
    return response.data;
  },

  async reviewRecord(
    recordId: number,
    payload: { final_status: 'present' | 'absent'; correction_reason: string }
  ): Promise<AttendanceRecord> {
    const response = await apiClient.patch<AttendanceRecord>(
      `/attendance/records/${recordId}/review`,
      payload
    );
    return response.data;
  },

  async listStudentSessions(): Promise<StudentAttendanceSession[]> {
    const response = await apiClient.get<StudentAttendanceSession[]>(
      '/attendance/student/sessions'
    );
    return response.data;
  },

  async submitSelfie(sessionId: number, file: File): Promise<StudentSelfieResponse> {
    const formData = new FormData();
    formData.append('file', file);
    const response = await apiClient.post<StudentSelfieResponse>(
      `/attendance/sessions/${sessionId}/selfie`,
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      }
    );
    return response.data;
  },
};
