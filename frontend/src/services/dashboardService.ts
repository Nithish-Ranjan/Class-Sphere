import { apiClient } from '@/services/api';
import { DashboardOverview } from '@/types';

export const dashboardService = {
  async getOverview(): Promise<DashboardOverview> {
    const response = await apiClient.get<DashboardOverview>('/dashboard/overview');
    return response.data;
  },
};
