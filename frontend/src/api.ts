import axios from 'axios';
import type {
  Folder,
  Feed,
  Article,
  PaginatedResponse,
  SearchResult,
  OPMLImportResult,
  Stats,
} from './types';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

export const foldersApi = {
  getAll: () => api.get<Folder[]>('/folders'),
  create: (name: string, parentId?: number) =>
    api.post<Folder>('/folders', { name, parent_id: parentId }),
  delete: (id: number) => api.delete(`/folders/${id}`),
};

export const feedsApi = {
  getAll: () => api.get<Feed[]>('/feeds'),
  get: (id: number) => api.get<Feed>(`/feeds/${id}`),
  create: (feedUrl: string, folderId?: number) =>
    api.post<Feed>('/feeds', { feed_url: feedUrl, folder_id: folderId }),
  update: (id: number, data: { title?: string; folder_id?: number }) =>
    api.put<Feed>(`/feeds/${id}`, data),
  delete: (id: number) => api.delete(`/feeds/${id}`),
  refresh: (id: number) => api.post(`/feeds/${id}/refresh`),
  refreshAll: () => api.post('/feeds/refresh-all'),
  markAllRead: (id: number) => api.post(`/feeds/${id}/mark-all-read`),
};

export const articlesApi = {
  getList: (params: {
    feed_id?: number;
    folder_id?: number;
    unread_only?: boolean;
    starred_only?: boolean;
    page?: number;
    page_size?: number;
  }) => api.get<PaginatedResponse<Article>>('/articles', { params }),
  get: (id: number) => api.get<Article>(`/articles/${id}`),
  update: (id: number, data: { is_read?: boolean; is_starred?: boolean }) =>
    api.patch<Article>(`/articles/${id}`, data),
};

export const searchApi = {
  search: (q: string, page = 1, page_size = 50) =>
    api.get<PaginatedResponse<SearchResult>>('/search', { params: { q, page, page_size } }),
};

export const opmlApi = {
  import: (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post<OPMLImportResult>('/opml/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  export: () =>
    api.get('/opml/export', {
      responseType: 'blob',
    }),
};

export const statsApi = {
  get: () => api.get<Stats>('/stats'),
};

export default api;
