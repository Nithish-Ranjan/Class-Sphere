import { apiClient } from '@/services/api';
import { AcademicStructure } from '@/types';

export const academicService = {
  async getStructure(departmentId?: number): Promise<AcademicStructure> {
    const response = await apiClient.get<AcademicStructure>('/academic/structure', {
      params: departmentId ? { department_id: departmentId } : undefined,
    });
    return response.data;
  },
};
