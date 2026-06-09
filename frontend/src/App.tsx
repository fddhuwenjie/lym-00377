import { useState, useEffect, useCallback, useRef } from 'react';
import {
  Rss,
  Star,
  Inbox,
  RefreshCw,
  Plus,
  Search,
  Upload,
  Download,
  ChevronRight,
  ChevronDown,
  X,
  Check,
  Bookmark,
  BookmarkCheck,
  ExternalLink,
  AlertCircle,
} from 'lucide-react';
import dayjs from 'dayjs';
import relativeTime from 'dayjs/plugin/relativeTime';
import 'dayjs/locale/zh-cn';

import {
  feedsApi,
  articlesApi,
  searchApi,
  opmlApi,
  statsApi,
} from './api';
import type {
  Feed,
  Article,
  Folder,
  Stats,
  FeedFilter,
  ViewMode,
  SearchResult,
} from './types';

dayjs.extend(relativeTime);
dayjs.locale('zh-cn');

function App() {
  const [feeds, setFeeds] = useState<Feed[]>([]);
  const [folders, setFolders] = useState<Folder[]>([]);
  const [articles, setArticles] = useState<Article[]>([]);
  const [selectedArticle, setSelectedArticle] = useState<Article | null>(null);
  const [selectedArticleIndex, setSelectedArticleIndex] = useState<number>(-1);
  const [feedFilter, setFeedFilter] = useState<FeedFilter>({ type: 'all' });
  const [viewMode, setViewMode] = useState<ViewMode>('all');
  const [stats, setStats] = useState<Stats | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [expandedFolders, setExpandedFolders] = useState<Set<number>>(new Set());
  const [showAddFeed, setShowAddFeed] = useState(false);
  const [newFeedUrl, setNewFeedUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingArticle, setLoadingArticle] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sidebarWidth] = useState(280);
  const [listWidth] = useState(400);

  const articlesRef = useRef<HTMLDivElement>(null);

  const loadData = useCallback(async () => {
    try {
      const [feedsRes, statsRes] = await Promise.all([
        feedsApi.getAll(),
        statsApi.get(),
      ]);
      setFeeds(feedsRes.data);
      setStats(statsRes.data);
    } catch (e) {
      console.error('Failed to load data:', e);
    }
  }, []);

  const loadArticles = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {
        unread_only: viewMode === 'unread',
        starred_only: viewMode === 'starred',
        page_size: 100,
      };

      if (feedFilter.type === 'feed') {
        params.feed_id = feedFilter.feedId;
      } else if (feedFilter.type === 'folder') {
        params.folder_id = feedFilter.folderId;
      }

      const res = await articlesApi.getList(params);
      setArticles(res.data.items);
      setSelectedArticle(null);
      setSelectedArticleIndex(-1);
    } catch (e) {
      console.error('Failed to load articles:', e);
      setError('加载文章失败');
    } finally {
      setLoading(false);
    }
  }, [feedFilter, viewMode]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    loadArticles();
  }, [loadArticles]);

  const handleSearch = useCallback(
    async (query: string) => {
      if (!query.trim()) {
        setSearchResults([]);
        setIsSearching(false);
        return;
      }

      setIsSearching(true);
      try {
        const res = await searchApi.search(query);
        setSearchResults(res.data.items);
      } catch (e) {
        console.error('Search failed:', e);
      } finally {
        setIsSearching(false);
      }
    },
    []
  );

  const selectArticle = useCallback(
    async (article: Article, index: number) => {
      setSelectedArticle(article);
      setSelectedArticleIndex(index);

      if (!article.is_read) {
        try {
          const res = await articlesApi.update(article.id, { is_read: true });
          setArticles((prev) =>
            prev.map((a) => (a.id === article.id ? res.data : a))
          );
          if (stats) {
            setStats({ ...stats, unread_articles: stats.unread_articles - 1 });
          }
        } catch (e) {
          console.error('Failed to mark as read:', e);
        }
      }

      setLoadingArticle(true);
      try {
        const res = await articlesApi.get(article.id);
        setSelectedArticle(res.data);
      } catch (e) {
        console.error('Failed to load article content:', e);
      } finally {
        setLoadingArticle(false);
      }
    },
    [stats]
  );

  const toggleStar = useCallback(
    async (article: Article) => {
      try {
        const res = await articlesApi.update(article.id, {
          is_starred: !article.is_starred,
        });
        setArticles((prev) =>
          prev.map((a) => (a.id === article.id ? res.data : a))
        );
        if (selectedArticle?.id === article.id) {
          setSelectedArticle(res.data);
        }
        if (stats) {
          const diff = res.data.is_starred ? 1 : -1;
          setStats({
            ...stats,
            starred_articles: stats.starred_articles + diff,
          });
        }
      } catch (e) {
        console.error('Failed to toggle star:', e);
      }
    },
    [selectedArticle, stats]
  );

  const toggleRead = useCallback(
    async (article: Article) => {
      try {
        const res = await articlesApi.update(article.id, {
          is_read: !article.is_read,
        });
        setArticles((prev) =>
          prev.map((a) => (a.id === article.id ? res.data : a))
        );
        if (selectedArticle?.id === article.id) {
          setSelectedArticle(res.data);
        }
        if (stats) {
          const diff = res.data.is_read ? -1 : 1;
          setStats({
            ...stats,
            unread_articles: stats.unread_articles + diff,
          });
        }
      } catch (e) {
        console.error('Failed to toggle read:', e);
      }
    },
    [selectedArticle, stats]
  );

  const handleAddFeed = useCallback(async () => {
    if (!newFeedUrl.trim()) return;

    try {
      await feedsApi.create(newFeedUrl.trim());
      setNewFeedUrl('');
      setShowAddFeed(false);
      loadData();
    } catch (e: any) {
      setError(e.response?.data?.detail || '添加订阅失败');
    }
  }, [newFeedUrl, loadData]);

  const handleRefreshAll = useCallback(async () => {
    try {
      await feedsApi.refreshAll();
      setTimeout(loadData, 2000);
      setTimeout(loadArticles, 2000);
    } catch (e) {
      console.error('Failed to refresh:', e);
    }
  }, [loadData, loadArticles]);

  const handleImportOPML = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (!file) return;

      try {
        await opmlApi.import(file);
        loadData();
        setTimeout(loadArticles, 3000);
      } catch (e: any) {
        setError(e.response?.data?.detail || '导入失败');
      }
      e.target.value = '';
    },
    [loadData, loadArticles]
  );

  const handleExportOPML = useCallback(async () => {
    try {
      const res = await opmlApi.export();
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'subscriptions.opml';
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (e) {
      console.error('Export failed:', e);
    }
  }, []);

  const toggleFolder = (folderId: number) => {
    setExpandedFolders((prev) => {
      const next = new Set(prev);
      if (next.has(folderId)) {
        next.delete(folderId);
      } else {
        next.add(folderId);
      }
      return next;
    });
  };

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }

      const articlesList = articles;

      switch (e.key.toLowerCase()) {
        case 'j':
          e.preventDefault();
          if (selectedArticleIndex < articlesList.length - 1) {
            const nextIndex = selectedArticleIndex + 1;
            const nextArticle = articlesList[nextIndex];
            selectArticle(nextArticle, nextIndex);
            const itemEl = document.querySelector(`[data-article-id="${nextArticle.id}"]`);
            itemEl?.scrollIntoView({ block: 'nearest' });
          }
          break;
        case 'k':
          e.preventDefault();
          if (selectedArticleIndex > 0) {
            const prevIndex = selectedArticleIndex - 1;
            const prevArticle = articlesList[prevIndex];
            selectArticle(prevArticle, prevIndex);
            const itemEl = document.querySelector(`[data-article-id="${prevArticle.id}"]`);
            itemEl?.scrollIntoView({ block: 'nearest' });
          }
          break;
        case 'o':
          e.preventDefault();
          if (selectedArticle) {
            window.open(selectedArticle.url, '_blank');
          }
          break;
        case 's':
          e.preventDefault();
          if (selectedArticle) {
            toggleStar(selectedArticle);
          }
          break;
        case 'm':
          e.preventDefault();
          if (selectedArticle) {
            toggleRead(selectedArticle);
          }
          break;
        case 'r':
          e.preventDefault();
          handleRefreshAll();
          break;
        case '/':
          e.preventDefault();
          const searchInput = document.getElementById('search-input');
          searchInput?.focus();
          break;
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedArticleIndex, articles, selectedArticle, selectArticle, toggleStar, toggleRead, handleRefreshAll]);

  const renderFolderTree = (folder: Folder, level = 0) => {
    const isExpanded = expandedFolders.has(folder.id);
    const totalUnread =
      folder.feeds.reduce((sum, f) => sum + f.unread_count, 0) +
      folder.children.reduce((sum, c) => {
        const countUnread = (f: Folder): number =>
          f.feeds.reduce((s, feed) => s + feed.unread_count, 0) +
          f.children.reduce((s, child) => s + countUnread(child), 0);
        return sum + countUnread(c);
      }, 0);

    return (
      <div key={folder.id}>
        <div
          className={`flex items-center py-1.5 px-2 cursor-pointer rounded hover:bg-gray-100 text-sm ${
            feedFilter.type === 'folder' && feedFilter.folderId === folder.id
              ? 'bg-blue-50 text-blue-700'
              : 'text-gray-700'
          }`}
          style={{ paddingLeft: `${12 + level * 16}px` }}
          onClick={() => setFeedFilter({ type: 'folder', folderId: folder.id })}
        >
          <button
            className="mr-1 p-0.5 hover:bg-gray-200 rounded"
            onClick={(e) => {
              e.stopPropagation();
              toggleFolder(folder.id);
            }}
          >
            {isExpanded ? (
              <ChevronDown size={14} />
            ) : (
              <ChevronRight size={14} />
            )}
          </button>
          <span className="flex-1 truncate">{folder.name}</span>
          {totalUnread > 0 && (
            <span className="text-xs text-gray-500 ml-2">{totalUnread}</span>
          )}
        </div>
        {isExpanded && (
          <>
            {folder.children.map((child) => renderFolderTree(child, level + 1))}
            {folder.feeds.map((feed) => (
              <div
                key={feed.id}
                className={`flex items-center py-1.5 px-2 cursor-pointer rounded hover:bg-gray-100 text-sm ${
                  feedFilter.type === 'feed' && feedFilter.feedId === feed.id
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-gray-700'
                }`}
                style={{ paddingLeft: `${28 + level * 16}px` }}
                onClick={() => setFeedFilter({ type: 'feed', feedId: feed.id })}
              >
                <Rss size={12} className="mr-2 text-orange-500 flex-shrink-0" />
                <span className="flex-1 truncate">{feed.title}</span>
                {feed.unread_count > 0 && (
                  <span className="text-xs text-gray-500 ml-2 flex-shrink-0">
                    {feed.unread_count}
                  </span>
                )}
                {feed.status === 'error' && (
                  <AlertCircle size={12} className="ml-1 text-red-500 flex-shrink-0" />
                )}
              </div>
            ))}
          </>
        )}
      </div>
    );
  };

  const uncategorizedFeeds = feeds.filter((f) => f.folder_id === null);
  const allUnread = stats?.unread_articles || 0;
  const allStarred = stats?.starred_articles || 0;

  return (
    <div className="h-screen flex flex-col bg-gray-50">
      <header className="h-12 bg-white border-b border-gray-200 flex items-center px-4 gap-4 flex-shrink-0">
        <div className="flex items-center gap-2">
          <Rss className="text-orange-500" size={24} />
          <h1 className="text-lg font-semibold text-gray-800">RSS Reader</h1>
        </div>

        <div className="flex-1 max-w-xl relative">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            id="search-input"
            type="text"
            placeholder="搜索文章标题、内容..."
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              handleSearch(e.target.value);
            }}
            className="w-full pl-9 pr-4 py-1.5 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
          {isSearching && (
            <RefreshCw size={16} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 animate-spin" />
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleRefreshAll}
            className="p-2 hover:bg-gray-100 rounded-lg text-gray-600"
            title="刷新全部 (R)"
          >
            <RefreshCw size={18} />
          </button>
          <label className="p-2 hover:bg-gray-100 rounded-lg text-gray-600 cursor-pointer" title="导入 OPML">
            <Upload size={18} />
            <input
              type="file"
              accept=".opml,.xml"
              className="hidden"
              onChange={handleImportOPML}
            />
          </label>
          <button
            onClick={handleExportOPML}
            className="p-2 hover:bg-gray-100 rounded-lg text-gray-600"
            title="导出 OPML"
          >
            <Download size={18} />
          </button>
          <button
            onClick={() => setShowAddFeed(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 transition-colors"
          >
            <Plus size={16} />
            添加订阅
          </button>
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">
        <aside
          className="bg-white border-r border-gray-200 overflow-y-auto scrollbar-thin flex-shrink-0"
          style={{ width: sidebarWidth }}
        >
          <div className="py-2">
            <div
              className={`flex items-center py-1.5 px-3 cursor-pointer rounded hover:bg-gray-100 text-sm mx-2 ${
                feedFilter.type === 'all' && viewMode === 'all' ? 'bg-blue-50 text-blue-700' : 'text-gray-700'
              }`}
              onClick={() => {
                setFeedFilter({ type: 'all' });
                setViewMode('all');
              }}
            >
              <Inbox size={16} className="mr-2" />
              <span className="flex-1">全部文章</span>
              {allUnread > 0 && (
                <span className="text-xs text-gray-500">{allUnread}</span>
              )}
            </div>
            <div
              className={`flex items-center py-1.5 px-3 cursor-pointer rounded hover:bg-gray-100 text-sm mx-2 ${
                viewMode === 'unread' ? 'bg-blue-50 text-blue-700' : 'text-gray-700'
              }`}
              onClick={() => {
                setFeedFilter({ type: 'all' });
                setViewMode('unread');
              }}
            >
              <Check size={16} className="mr-2 text-green-600" />
              <span className="flex-1">未读文章</span>
              {allUnread > 0 && (
                <span className="text-xs text-gray-500">{allUnread}</span>
              )}
            </div>
            <div
              className={`flex items-center py-1.5 px-3 cursor-pointer rounded hover:bg-gray-100 text-sm mx-2 ${
                viewMode === 'starred' ? 'bg-blue-50 text-blue-700' : 'text-gray-700'
              }`}
              onClick={() => {
                setFeedFilter({ type: 'all' });
                setViewMode('starred');
              }}
            >
              <Star size={16} className="mr-2 text-yellow-500" />
              <span className="flex-1">星标文章</span>
              {allStarred > 0 && (
                <span className="text-xs text-gray-500">{allStarred}</span>
              )}
            </div>
          </div>

          <div className="border-t border-gray-200 py-2">
            <div className="px-3 py-1 text-xs font-medium text-gray-500 uppercase tracking-wider">
              订阅源
            </div>
            {folders.map((folder) => renderFolderTree(folder))}
            {uncategorizedFeeds.map((feed) => (
              <div
                key={feed.id}
                className={`flex items-center py-1.5 px-3 cursor-pointer rounded hover:bg-gray-100 text-sm mx-2 ${
                  feedFilter.type === 'feed' && feedFilter.feedId === feed.id
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-gray-700'
                }`}
                onClick={() => setFeedFilter({ type: 'feed', feedId: feed.id })}
              >
                <Rss size={12} className="mr-2 text-orange-500 flex-shrink-0" />
                <span className="flex-1 truncate">{feed.title}</span>
                {feed.unread_count > 0 && (
                  <span className="text-xs text-gray-500 ml-2 flex-shrink-0">
                    {feed.unread_count}
                  </span>
                )}
                {feed.status === 'error' && (
                  <AlertCircle size={12} className="ml-1 text-red-500 flex-shrink-0" />
                )}
              </div>
            ))}
          </div>
        </aside>

        <div
          className="bg-white border-r border-gray-200 overflow-y-auto scrollbar-thin flex-shrink-0"
          style={{ width: listWidth }}
          ref={articlesRef}
        >
          {searchQuery && searchResults.length > 0 ? (
            <div>
              <div className="px-4 py-2 bg-gray-50 border-b border-gray-200 text-sm text-gray-600">
                搜索结果: {searchResults.length} 条
              </div>
              {searchResults.map((result) => (
                <div
                  key={result.id}
                  data-article-id={result.id}
                  className={`article-item p-4 border-b border-gray-100 cursor-pointer ${
                    selectedArticle?.id === result.id ? 'selected' : ''
                  }`}
                  onClick={() => {
                    const idx = articles.findIndex((a) => a.id === result.id);
                    if (idx >= 0) {
                      selectArticle(articles[idx], idx);
                    }
                  }}
                >
                  <div className="flex items-start gap-2">
                    {result.is_starred && (
                      <BookmarkCheck size={14} className="text-yellow-500 mt-0.5 flex-shrink-0" />
                    )}
                    <div className="flex-1 min-w-0">
                      <div
                        className={`text-sm ${
                          result.is_read ? 'text-gray-500' : 'text-gray-900 font-medium'
                        }`}
                      >
                        {result.title}
                      </div>
                      <div className="flex items-center gap-2 mt-1 text-xs text-gray-500">
                        <span className="truncate">{result.feed_title}</span>
                        <span>·</span>
                        <span>{dayjs(result.published_at).fromNow()}</span>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <>
              <div className="px-4 py-2 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
                <span className="text-sm text-gray-600">
                  {feedFilter.type === 'feed'
                    ? feeds.find((f) => f.id === feedFilter.feedId)?.title || '文章'
                    : '全部文章'}
                </span>
                <span className="text-xs text-gray-500">
                  {articles.length} 篇
                </span>
              </div>
              {loading ? (
                <div className="flex items-center justify-center py-20">
                  <RefreshCw size={24} className="animate-spin text-gray-400" />
                </div>
              ) : articles.length === 0 ? (
                <div className="text-center py-20 text-gray-500">
                  <Inbox size={48} className="mx-auto mb-3 text-gray-300" />
                  <p>暂无文章</p>
                  <p className="text-sm mt-1">点击"添加订阅"开始阅读</p>
                </div>
              ) : (
                articles.map((article, index) => (
                  <div
                    key={article.id}
                    data-article-id={article.id}
                    className={`article-item p-4 border-b border-gray-100 cursor-pointer ${
                      selectedArticle?.id === article.id ? 'selected' : ''
                    }`}
                    onClick={() => selectArticle(article, index)}
                  >
                    <div className="flex items-start gap-2">
                      {article.is_starred && (
                        <BookmarkCheck size={14} className="text-yellow-500 mt-0.5 flex-shrink-0" />
                      )}
                      <div className="flex-1 min-w-0">
                        <div
                          className={`text-sm ${
                            article.is_read ? 'text-gray-500' : 'text-gray-900 font-medium'
                          }`}
                        >
                          {article.title}
                        </div>
                        <div className="flex items-center gap-2 mt-1 text-xs text-gray-500">
                          <span className="truncate">{article.feed_title}</span>
                          <span>·</span>
                          <span>{dayjs(article.published_at).fromNow()}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </>
          )}
        </div>

        <main className="flex-1 overflow-y-auto scrollbar-thin bg-gray-50">
          {!selectedArticle ? (
            <div className="flex items-center justify-center h-full text-gray-500">
              <div className="text-center">
                <Rss size={64} className="mx-auto mb-4 text-gray-300" />
                <p className="text-lg">选择一篇文章开始阅读</p>
                <p className="text-sm mt-2 text-gray-400">
                  快捷键: J/K 移动, O 打开, S 星标, M 标记已读, R 刷新
                </p>
              </div>
            </div>
          ) : (
            <article className="max-w-3xl mx-auto px-8 py-8">
              <header className="mb-6">
                <h1 className="text-2xl font-bold text-gray-900 mb-3">
                  {selectedArticle.title}
                </h1>
                <div className="flex items-center gap-3 text-sm text-gray-600 mb-4">
                  <span className="font-medium">{selectedArticle.feed_title}</span>
                  <span>·</span>
                  <span>{dayjs(selectedArticle.published_at).format('YYYY-MM-DD HH:mm')}</span>
                  {selectedArticle.author && (
                    <>
                      <span>·</span>
                      <span>{selectedArticle.author}</span>
                    </>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => toggleRead(selectedArticle)}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm transition-colors ${
                      selectedArticle.is_read
                        ? 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                        : 'bg-blue-50 text-blue-600 hover:bg-blue-100'
                    }`}
                  >
                    {selectedArticle.is_read ? <Check size={16} /> : <X size={16} />}
                    {selectedArticle.is_read ? '已读' : '未读'}
                  </button>
                  <button
                    onClick={() => toggleStar(selectedArticle)}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm transition-colors ${
                      selectedArticle.is_starred
                        ? 'bg-yellow-50 text-yellow-600 hover:bg-yellow-100'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {selectedArticle.is_starred ? (
                      <BookmarkCheck size={16} />
                    ) : (
                      <Bookmark size={16} />
                    )}
                    {selectedArticle.is_starred ? '已星标' : '星标'}
                  </button>
                  <a
                    href={selectedArticle.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-gray-100 hover:bg-gray-200 rounded-lg text-sm text-gray-600 transition-colors"
                  >
                    <ExternalLink size={16} />
                    原文链接
                  </a>
                </div>
              </header>

              {loadingArticle ? (
                <div className="flex items-center justify-center py-20">
                  <RefreshCw size={24} className="animate-spin text-gray-400" />
                </div>
              ) : (
                <div
                  className="article-content prose max-w-none text-gray-800 leading-relaxed"
                  dangerouslySetInnerHTML={{
                    __html: selectedArticle.content || selectedArticle.summary || '<p>暂无内容</p>',
                  }}
                />
              )}

              {!selectedArticle.full_content_fetched && !loadingArticle && (
                <div className="mt-8 p-4 bg-blue-50 rounded-lg border border-blue-200">
                  <p className="text-sm text-blue-700">
                    本文仅显示摘要，正在获取全文...
                  </p>
                </div>
              )}
            </article>
          )}
        </main>
      </div>

      {showAddFeed && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-2xl w-full max-w-md mx-4">
            <div className="p-6">
              <h2 className="text-xl font-semibold text-gray-900 mb-4">添加订阅</h2>
              <div className="mb-4">
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  RSS 地址
                </label>
                <input
                  type="url"
                  value={newFeedUrl}
                  onChange={(e) => setNewFeedUrl(e.target.value)}
                  placeholder="https://example.com/feed.xml"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleAddFeed();
                  }}
                  autoFocus
                />
              </div>
              {error && (
                <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-600">
                  {error}
                </div>
              )}
              <div className="flex justify-end gap-3">
                <button
                  onClick={() => {
                    setShowAddFeed(false);
                    setNewFeedUrl('');
                    setError(null);
                  }}
                  className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={handleAddFeed}
                  className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  添加
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
