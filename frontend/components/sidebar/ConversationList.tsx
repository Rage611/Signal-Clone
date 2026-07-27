'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { Settings, SquarePen, Search, Moon, Sun, LogOut, Loader2, AlertCircle } from 'lucide-react';
import { ConversationListItem } from './ConversationListItem';
import { NewConversationModal } from './NewConversationModal';
import { SettingsModal } from './SettingsModal';
import { useAuthStore } from '@/store/auth-store';
import { useConversations } from '@/hooks/useConversations';

interface ConversationListProps {
  selectedId?: string;
  onSelectConversation?: (id: string) => void;
  isDarkMode?: boolean;
  onToggleDarkMode?: () => void;
}

const getInitials = (name: string) => {
  if (!name || !name.trim()) return '?';
  const parts = name.trim().split(' ');
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
};

export const ConversationList: React.FC<ConversationListProps> = ({
  selectedId,
  onSelectConversation,
  isDarkMode = false,
  onToggleDarkMode,
}) => {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);

  // Debounce search query by 300ms
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchQuery);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Global Keyboard Shortcuts (Ctrl+K / Cmd+K / Slash to search)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        searchInputRef.current?.focus();
      } else if (
        e.key === '/' &&
        document.activeElement?.tagName !== 'INPUT' &&
        document.activeElement?.tagName !== 'TEXTAREA'
      ) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const {
    data: conversations = [],
    isLoading,
    isError,
    error,
  } = useConversations(debouncedSearch);

  const handleLogout = async () => {
    await useAuthStore.getState().logout();
    router.push('/login');
  };

  const displayName = user?.display_name || 'Signal User';

  return (
    <aside className="w-full md:w-[320px] shrink-0 bg-sidebar border-r border-border flex flex-col h-full select-none">
      {/* Sidebar Header with User Profile */}
      <div className="p-3.5 flex items-center justify-between border-b border-border/50">
        <div className="flex items-center gap-2.5 min-w-0 pr-1">
          {/* User Avatar */}
          {user?.avatar_url ? (
            <img
              src={user.avatar_url}
              alt={displayName}
              className="w-9 h-9 rounded-full object-cover border border-border/50 shrink-0"
            />
          ) : (
            <div className="w-9 h-9 rounded-full bg-accent text-white font-semibold flex items-center justify-center text-xs shadow-xs shrink-0">
              {getInitials(displayName)}
            </div>
          )}

          {/* User Display Name */}
          <div className="min-w-0">
            <h1 className="text-sm font-bold text-primary truncate leading-tight">
              {displayName}
            </h1>
            <p className="text-[11px] text-secondary truncate flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-online-indicator inline-block" />
              Online
            </p>
          </div>
        </div>

        {/* Header Action Buttons */}
        <div className="flex items-center gap-0.5 shrink-0">
          {/* Dark Mode Toggle */}
          <button
            onClick={onToggleDarkMode}
            title="Toggle Light/Dark Theme"
            className="p-1.5 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors cursor-pointer"
          >
            {isDarkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          {/* New Conversation Button */}
          <button
            onClick={() => setIsModalOpen(true)}
            title="New Conversation"
            className="p-1.5 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors cursor-pointer"
          >
            <SquarePen className="w-4 h-4" />
          </button>

          {/* Settings Button */}
          <button
            onClick={() => setIsSettingsOpen(true)}
            title="Settings & Preferences"
            className="p-1.5 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors cursor-pointer"
          >
            <Settings className="w-4 h-4" />
          </button>

          {/* Logout Button */}
          <button
            onClick={handleLogout}
            title="Log Out"
            className="p-1.5 text-secondary hover:text-red-500 hover:bg-border/40 rounded-full transition-colors cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Search Input */}
      <div className="p-3">
        <div className="relative flex items-center">
          <Search className="w-4 h-4 absolute left-3 text-secondary pointer-events-none" />
          <input
            ref={searchInputRef}
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search conversations... (Ctrl+K)"
            className="w-full bg-main border border-border/60 rounded-xl pl-9 pr-3 py-2 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
          />
        </div>
      </div>

      {/* Scrollable Conversation List */}
      <div className="flex-1 overflow-y-auto px-2 space-y-1">
        {isLoading ? (
          <div className="space-y-2 p-2">
            {[1, 2, 3, 4, 5].map((i) => (
              <div
                key={i}
                className="flex items-center gap-3 p-3 rounded-xl animate-pulse bg-border/20"
              >
                <div className="w-12 h-12 rounded-full bg-border/40 shrink-0" />
                <div className="flex-1 space-y-2">
                  <div className="h-4 bg-border/40 rounded w-3/4" />
                  <div className="h-3 bg-border/30 rounded w-1/2" />
                </div>
              </div>
            ))}
          </div>
        ) : isError ? (
          <div className="p-4 my-2 mx-1 rounded-xl bg-red-500/10 border border-red-500/20 text-red-500 text-xs flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Failed to load conversations</p>
              <p className="opacity-90 mt-0.5">{error?.message || 'Please try again later'}</p>
            </div>
          </div>
        ) : conversations.length > 0 ? (
          conversations.map((conv) => (
            <ConversationListItem
              key={conv.id}
              id={conv.id}
              name={conv.name}
              avatarUrl={conv.avatar_url}
              lastMessage={conv.last_message}
              unreadCount={conv.unread_count}
              updatedAt={conv.updated_at}
              isSelected={selectedId === String(conv.id)}
              onClick={() => onSelectConversation?.(String(conv.id))}
            />
          ))
        ) : (
          <div className="p-6 text-center text-secondary text-sm space-y-2">
            <p>No conversations found</p>
            {searchQuery && (
              <p className="text-xs opacity-75">Try a different search term</p>
            )}
          </div>
        )}
      </div>

      {/* New Conversation Modal */}
      <NewConversationModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
      />

      {/* Settings Modal */}
      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        isDarkMode={isDarkMode}
        onToggleDarkMode={onToggleDarkMode}
      />
    </aside>
  );
};

