import { PortalScope, apiClient } from '@/services/api';
import { LoginResponse, UserProfile } from '@/types';

export const authService = {
  async login(
    email: string,
    password: string,
    portal: PortalScope
  ): Promise<LoginResponse> {
    const response = await apiClient.post<LoginResponse>('/auth/login', {
      email,
      password,
      portal,
    });
    return response.data;
  },

  async logout(portal?: PortalScope): Promise<void> {
    await apiClient.post('/auth/logout', undefined, { _portalScope: portal });
  },

  async getMe(portal?: PortalScope): Promise<UserProfile> {
    const response = await apiClient.get<UserProfile>('/auth/me', {
      _portalScope: portal,
    });
    return response.data;
  },

  async updateSettings(
    payload: {
      full_name?: string;
      current_password?: string;
      new_password?: string;
    },
    portal?: PortalScope
  ): Promise<UserProfile> {
    const response = await apiClient.patch<UserProfile>('/auth/settings', payload, {
      _portalScope: portal,
    });
    return response.data;
  },
};
