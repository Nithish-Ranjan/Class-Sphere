import { apiClient } from '@/services/api';
import {
  FacultyCreatePayload,
  FacultyListResponse,
  FacultyUpdatePayload,
  Teacher,
  TeacherAssignmentPayload,
} from '@/types';

export interface FacultyQueryParams {
  search?: string;
  department_id?: number;
  class_id?: number;
  section_id?: number;
  include_inactive?: boolean;
}

export const facultyService = {
  async list(params?: FacultyQueryParams): Promise<FacultyListResponse> {
    const response = await apiClient.get<FacultyListResponse>('/faculty', {
      params,
    });
    return response.data;
  },

  async get(teacherId: number): Promise<Teacher> {
    const response = await apiClient.get<Teacher>(`/faculty/${teacherId}`);
    return response.data;
  },

  async create(payload: FacultyCreatePayload): Promise<Teacher> {
    const response = await apiClient.post<Teacher>('/faculty', payload);
    return response.data;
  },

  async update(teacherId: number, payload: FacultyUpdatePayload): Promise<Teacher> {
    const response = await apiClient.patch<Teacher>(`/faculty/${teacherId}`, payload);
    return response.data;
  },

  async updateAssignments(
    teacherId: number,
    assignments: TeacherAssignmentPayload[]
  ): Promise<Teacher> {
    const response = await apiClient.put<Teacher>(`/faculty/${teacherId}/assignments`, {
      assignments,
    });
    return response.data;
  },

  async updateStatus(teacherId: number, is_active: boolean): Promise<Teacher> {
    const response = await apiClient.patch<Teacher>(`/faculty/${teacherId}/status`, {
      is_active,
    });
    return response.data;
  },

  async enableLogin(
    teacherId: number,
    password: string
  ): Promise<{ teacher_id: number; user_id: number; email: string; full_name: string; message: string }> {
    const response = await apiClient.post(`/faculty/${teacherId}/enable-login`, {
      password,
    });
    return response.data;
  },
};
