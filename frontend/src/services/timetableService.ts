import { apiClient } from '@/services/api';
import {
  ExtractionJobResponse,
  RecipientDetectionResponse,
  SubjectStaffMappingItem,
  TimetableEntry,
  TimetableExtractionResponse,
  TimetablePublishResponse,
  TimetableSummary,
  TimetableValidationResponse,
} from '@/types';

export const timetableService = {
  async detectRecipients(params: {
    academic_year_id: number;
    semester_id?: number;
    department_id: number;
    class_id: number;
    section_id: number;
  }): Promise<RecipientDetectionResponse> {
    const response = await apiClient.get<RecipientDetectionResponse>(
      '/timetables/recipients',
      { params }
    );
    return response.data;
  },

  async startExtractionJob(
    formData: FormData,
    onProgress?: (percent: number) => void
  ): Promise<ExtractionJobResponse> {
    const response = await apiClient.post<ExtractionJobResponse>(
      '/timetables/extraction-jobs',
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 30000,
        onUploadProgress: (event) => {
          if (onProgress && event.total) {
            onProgress(Math.round((event.loaded * 100) / event.total));
          }
        },
      }
    );
    return response.data;
  },

  async getExtractionJobStatus(jobId: string): Promise<ExtractionJobResponse> {
    const response = await apiClient.get<ExtractionJobResponse>(
      `/timetables/extraction-jobs/${jobId}`,
      { timeout: 10000 }
    );
    return response.data;
  },

  async cancelExtractionJob(jobId: string): Promise<ExtractionJobResponse> {
    const response = await apiClient.post<ExtractionJobResponse>(
      `/timetables/extraction-jobs/${jobId}/cancel`,
      undefined,
      { timeout: 10000 }
    );
    return response.data;
  },

  async extractAndValidate(
    formData: FormData,
    onProgress?: (percent: number) => void
  ): Promise<TimetableExtractionResponse> {
    const response = await apiClient.post<TimetableExtractionResponse>(
      '/timetables/extract',
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 150000,
        onUploadProgress: (event) => {
          if (onProgress && event.total) {
            onProgress(Math.round((event.loaded * 100) / event.total));
          }
        },
      }
    );
    return response.data;
  },

  async revalidateEntries(payload: {
    academic_year_id: number;
    semester_id?: number;
    department_id: number;
    class_id: number;
    section_id: number;
    entries: TimetableEntry[];
    subject_staff_mappings?: SubjectStaffMappingItem[];
  }): Promise<TimetableValidationResponse> {
    const response = await apiClient.post<TimetableValidationResponse>(
      '/timetables/validate',
      payload
    );
    return response.data;
  },

  async publish(
    formData: FormData,
    onProgress?: (percent: number) => void
  ): Promise<TimetablePublishResponse> {
    const response = await apiClient.post<TimetablePublishResponse>(
      '/timetables/publish',
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
        onUploadProgress: (event) => {
          if (onProgress && event.total) {
            onProgress(Math.round((event.loaded * 100) / event.total));
          }
        },
      }
    );
    return response.data;
  },

  async list(params?: {
    academic_year_id?: number;
    semester_id?: number;
    department_id?: number;
  }): Promise<TimetableSummary[]> {
    const response = await apiClient.get<TimetableSummary[]>('/timetables', {
      params,
    });
    return response.data;
  },

  async fetchVersionFileBlobUrl(versionId: number): Promise<string> {
    const response = await apiClient.get<Blob>(
      `/timetables/versions/${versionId}/file`,
      { responseType: 'blob' }
    );
    return URL.createObjectURL(response.data);
  },
};
