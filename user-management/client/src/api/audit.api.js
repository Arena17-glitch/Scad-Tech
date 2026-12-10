import apiClient from './client';
import { cleanParams } from '../views/shared/rbacHelpers';

export const auditApi = {
  async list(params = {}) {
    const { data } = await apiClient.get('/audit-logs/', { params: cleanParams(params) });
    return data;
  },
};

export default auditApi;
