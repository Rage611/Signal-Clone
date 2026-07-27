'use client';

import React from 'react';
import { MessageSummary } from '@/lib/api-client';

export interface ConversationListItemProps {
  id: number | string;
  name?: string | null;
  avatarUrl?: string | null;
  lastMessage?: MessageSummary | null;
  lastMessagePreview?: string;
  timestamp?: string;
  updatedAt?: string;
  unreadCount?: number;
  isOnline?: boolean;
  isSelected?: boolean;
  onClick?: () => void;
}

// Generate consistent background color based on name for initials avatar
const getAvatarColor = (name: string) => {
  const colors = [
    'bg-blue-600',
    'bg-emerald-600',
    'bg-purple-600',
    'bg-amber-600',
    'bg-rose-600',
    'bg-indigo-600',
    'bg-teal-600',
  ];
  let hash = 0;
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash);
  }
  return colors[Math.abs(hash) % colors.length];
};

const getInitials = (name: string) => {
  if (!name || !name.trim()) return '?';
  const parts = name.trim().split(' ');
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
};

const formatTimestamp = (dateStr?: string) => {
  if (!dateStr) return '';
  if (!dateStr.includes('T') && !dateStr.includes('-')) return dateStr;
  try {
    const date = new Date(dateStr);
    if (isNaN(date.getTime())) return dateStr;
    const now = new Date();
    if (date.toDateString() === now.toDateString()) {
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }
    const yest = new Date(now);
    yest.setDate(now.getDate() - 1);
    if (date.toDateString() === yest.toDateString()) {
      return 'Yesterday';
    }
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' });
  } catch {
    return dateStr;
  }
};

export const ConversationListItem: React.FC<ConversationListItemProps> = ({
  name,
  avatarUrl,
  lastMessage,
  lastMessagePreview,
  timestamp,
  updatedAt,
  unreadCount = 0,
  isOnline = false,
  isSelected = false,
  onClick,
}) => {
  const displayName = name || 'Direct Chat';
  const previewText = lastMessagePreview || lastMessage?.content || 'No messages yet';
  const timeDisplay = formatTimestamp(timestamp || lastMessage?.created_at || updatedAt);

  return (
    <div
      onClick={onClick}
      className={`group flex items-center gap-3 p-3 rounded-xl cursor-pointer transition-colors duration-150 ${
        isSelected
          ? 'bg-accent/15 dark:bg-accent/20'
          : 'hover:bg-border/40 dark:hover:bg-border/30'
      }`}
    >
      {/* Avatar Container with Online Indicator */}
      <div className="relative shrink-0">
        {avatarUrl ? (
          <img
            src={avatarUrl}
            alt={displayName}
            className="w-12 h-12 rounded-full object-cover border border-border/50"
          />
        ) : (
          <div
            className={`w-12 h-12 rounded-full ${getAvatarColor(
              displayName
            )} text-white font-semibold flex items-center justify-center text-base shadow-sm`}
          >
            {getInitials(displayName)}
          </div>
        )}

        {isOnline && (
          <span className="absolute bottom-0 right-0 w-3.5 h-3.5 bg-online-indicator rounded-full border-2 border-sidebar" />
        )}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex justify-between items-baseline mb-1">
          <h3 className="text-sm font-semibold text-primary truncate leading-tight">
            {displayName}
          </h3>
          <span className="text-xs text-secondary shrink-0 ml-2">
            {timeDisplay}
          </span>
        </div>
        <div className="flex justify-between items-center">
          <p className="text-xs text-secondary truncate pr-2">
            {previewText}
          </p>

          {unreadCount > 0 && (
            <span className="shrink-0 bg-unread-badge text-white text-[11px] font-bold px-2 py-0.5 rounded-full min-w-[20px] text-center shadow-xs">
              {unreadCount > 99 ? '99+' : unreadCount}
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
