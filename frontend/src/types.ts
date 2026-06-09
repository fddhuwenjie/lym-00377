export interface Folder {
  id: number;
  name: string;
  parent_id: number | null;
  created_at: string;
  updated_at: string | null;
  children: Folder[];
  feeds: Feed[];
}

export interface Feed {
  id: number;
  title: string;
  feed_url: string;
  url: string;
  description: string | null;
  folder_id: number | null;
  status: string;
  error_count: number;
  last_error: string | null;
  last_fetched_at: string | null;
  created_at: string;
  updated_at: string | null;
  unread_count: number;
}

export interface Article {
  id: number;
  feed_id: number;
  guid: string | null;
  url: string;
  title: string;
  summary: string | null;
  content: string | null;
  author: string | null;
  published_at: string;
  is_read: boolean;
  is_starred: boolean;
  tags: string | null;
  full_content_fetched: boolean;
  feed_title: string | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface SearchResult {
  id: number;
  title: string;
  url: string;
  summary: string | null;
  published_at: string;
  is_read: boolean;
  is_starred: boolean;
  feed_title: string | null;
  rank: number;
}

export interface OPMLImportResult {
  imported: number;
  updated: number;
  failed: number;
  errors: string[];
}

export interface Stats {
  total_feeds: number;
  total_articles: number;
  unread_articles: number;
  starred_articles: number;
  error_feeds: number;
}

export type ViewMode = 'all' | 'unread' | 'starred';
export type FeedFilter = { type: 'all' } | { type: 'feed'; feedId: number } | { type: 'folder'; folderId: number };
