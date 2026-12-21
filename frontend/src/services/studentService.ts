import { apiClient } from '@/services/api';
import {
  ActivityComparisonResponse,
  FaceEnrollmentResponse,
  StudentActivityResponse,
  StudentCreatePayload,
  StudentDashboardResponse,
  StudentDeleteResponse,
  StudentListResponse,
  StudentManagementActionResponse,
  StudentProfile,
  StudentReassignPayload,
  StudentUpdatePayload,
} from '@/types';

export const studentService = {
  async list(params?: {
    department_id?: number;
    class_id?: number;
    section_id?: number;
    search?: string;
  }): Promise<StudentListResponse> {
    const response = await apiClient.get<StudentListResponse>('/students', { params });
    return response.data;
  },

  async getDetail(studentId: number): Promise<StudentProfile> {
    const response = await apiClient.get<StudentProfile>(`/students/${studentId}`);
    return response.data;
  },

  async update(
    studentId: number,
    payload: StudentUpdatePayload
  ): Promise<StudentManagementActionResponse> {
    const response = await apiClient.patch<StudentManagementActionResponse>(
      `/students/${studentId}`,
      payload
    );
    return response.data;
  },

  async create(payload: StudentCreatePayload): Promise<StudentProfile> {
    const response = await apiClient.post<StudentProfile>('/students', payload);
    return response.data;
  },

  async bulkImport(students: StudentCreatePayload[]): Promise<StudentListResponse> {
    const response = await apiClient.post<StudentListResponse>('/students/bulk', {
      students,
    });
    return response.data;
  },

  async removeEnrollment(studentId: number): Promise<StudentManagementActionResponse> {
    const response = await apiClient.post<StudentManagementActionResponse>(
      `/students/${studentId}/remove-enrollment`
    );
    return response.data;
  },

  async reassign(
    studentId: number,
    payload: StudentReassignPayload
  ): Promise<StudentManagementActionResponse> {
    const response = await apiClient.patch<StudentManagementActionResponse>(
      `/students/${studentId}/assignment`,
      payload
    );
    return response.data;
  },

  async updateStatus(
    studentId: number,
    isActive: boolean
  ): Promise<StudentManagementActionResponse> {
    const response = await apiClient.patch<StudentManagementActionResponse>(
      `/students/${studentId}/status`,
      { is_active: isActive }
    );
    return response.data;
  },

  async permanentlyDelete(studentId: number): Promise<StudentDeleteResponse> {
    const response = await apiClient.delete<StudentDeleteResponse>(`/students/${studentId}`);
    return response.data;
  },

  async getMyProfile(): Promise<StudentProfile> {
    const response = await apiClient.get<StudentProfile>('/students/me');
    return response.data;
  },

  async getDashboard(): Promise<StudentDashboardResponse> {
    const response = await apiClient.get<StudentDashboardResponse>('/students/me/dashboard');
    return response.data;
  },

  async getActivity(params?: {
    category?: string;
    subject_name?: string;
    date_from?: string;
    date_to?: string;
  }): Promise<StudentActivityResponse> {
    const response = await apiClient.get<StudentActivityResponse>('/students/me/activity', {
      params,
    });
    return response.data;
  },

  async getActivityComparison(params?: {
    category?: string;
    subject_name?: string;
    date_from?: string;
    date_to?: string;
  }): Promise<ActivityComparisonResponse> {
    const response = await apiClient.get<ActivityComparisonResponse>(
      '/students/me/activity-comparison',
      { params }
    );
    return response.data;
  },

  async seedDemoActivity(): Promise<{
    created_count: number;
    message: string;
    is_simulated_demo: boolean;
  }> {
    const response = await apiClient.post<{
      created_count: number;
      message: string;
      is_simulated_demo: boolean;
    }>('/students/me/activity/demo-seed');
    return response.data;
  },

  async resetDemoActivity(): Promise<{ deleted: number }> {
    const response = await apiClient.delete<{ deleted: number }>(
      '/students/me/activity/demo-reset'
    );
    return response.data;
  },

  async updateConsent(payload: {
    consent_given: boolean;
    manual_attendance_only?: boolean;
  }): Promise<StudentProfile> {
    const response = await apiClient.post<StudentProfile>('/students/me/consent', payload);
    return response.data;
  },

  async enrollFace(file: File): Promise<FaceEnrollmentResponse> {
    const formData = new FormData();
    formData.append('file', file);
    const response = await apiClient.post<FaceEnrollmentResponse>(
      '/students/me/enroll-face',
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      }
    );
    return response.data;
  },
};
