import { apiClient } from '@/services/api';
import {
  EmergencyContact,
  EmergencyContactCandidate,
  NotificationItem,
  NotificationListResponse,
  SosIncident,
  SosListResponse,
} from '@/types';

export const notificationsSosService = {
  async listNotifications(unreadOnly = false): Promise<NotificationListResponse> {
    const response = await apiClient.get<NotificationListResponse>('/notifications', {
      params: { unread_only: unreadOnly },
    });
    return response.data;
  },

  async markRead(notificationId: number): Promise<NotificationItem> {
    const response = await apiClient.post<NotificationItem>(
      `/notifications/${notificationId}/read`
    );
    return response.data;
  },

  async markAllRead(): Promise<{ marked_read: number }> {
    const response = await apiClient.post<{ marked_read: number }>('/notifications/read-all');
    return response.data;
  },

  async listEmergencyContacts(): Promise<EmergencyContact[]> {
    const response = await apiClient.get<EmergencyContact[]>('/sos/emergency-contacts');
    return response.data;
  },

  async listEmergencyContactCandidates(): Promise<EmergencyContactCandidate[]> {
    const response = await apiClient.get<EmergencyContactCandidate[]>(
      '/sos/emergency-contacts/candidates'
    );
    return response.data;
  },

  async addEmergencyContact(payload: {
    user_id: number;
    role_label: string;
  }): Promise<EmergencyContact> {
    const response = await apiClient.post<EmergencyContact>('/sos/emergency-contacts', payload);
    return response.data;
  },

  async deleteEmergencyContact(contactId: number): Promise<void> {
    await apiClient.delete(`/sos/emergency-contacts/${contactId}`);
  },

  async submitStudentSos(payload: {
    emergency_category: string;
    description?: string;
  }): Promise<SosIncident> {
    const response = await apiClient.post<SosIncident>('/sos/student', payload);
    return response.data;
  },

  async submitFacultySos(payload: {
    emergency_category: string;
    description?: string;
  }): Promise<SosIncident> {
    const response = await apiClient.post<SosIncident>('/sos/faculty', payload);
    return response.data;
  },

  async listSos(): Promise<SosListResponse> {
    const response = await apiClient.get<SosListResponse>('/sos');
    return response.data;
  },

  async acknowledgeSos(incidentId: number): Promise<SosIncident> {
    const response = await apiClient.post<SosIncident>(`/sos/${incidentId}/acknowledge`);
    return response.data;
  },

  async resolveSos(incidentId: number, resolutionDetails: string): Promise<SosIncident> {
    const response = await apiClient.post<SosIncident>(`/sos/${incidentId}/resolve`, {
      resolution_details: resolutionDetails,
    });
    return response.data;
  },
};
