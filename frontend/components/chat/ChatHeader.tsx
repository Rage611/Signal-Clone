'use client';

import React, { useState } from 'react';
import { Phone, Video, MoreVertical, ArrowLeft } from 'lucide-react';
import { GroupInfoModal } from './GroupInfoModal';

export interface HeaderConversation {
  id: string | number;
  name?: string | null;
  avatarUrl?: string | null;
  avatar_url?: string | null;
  type: string; // 'direct' | 'group' | 'DIRECT' | 'GROUP'
  isOnline?: boolean;
  memberCount?: number;
  lastSeen?: string | null;
  participants?: { is_online: boolean }[];
}

interface ChatHeaderProps {
  conversation: HeaderConversation;
  onBackMobile?: () => void;
}

const getInitials = (name: string) => {
  if (!name || !name.trim()) return '?';
  const parts = name.trim().split(' ');
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
};

export const ChatHeader: React.FC<ChatHeaderProps> = ({
  conversation,
  onBackMobile,
}) => {
  const [isGroupInfoOpen, setIsGroupInfoOpen] = useState(false);
  const isGroup = conversation.type.toLowerCase() === 'group';
  const displayName = conversation.name || (isGroup ? 'Group Chat' : 'Direct Chat');
  const avatar = conversation.avatarUrl || conversation.avatar_url;
  const convIdNum = typeof conversation.id === 'number' ? conversation.id : parseInt(String(conversation.id), 10);

  let statusText = '';
  if (isGroup) {
    const count = conversation.memberCount ?? conversation.participants?.length ?? 0;
    statusText = `${count} members • Click for group info`;
  } else {
    const isOnline = conversation.isOnline ?? false;
    statusText = isOnline ? 'Online' : conversation.lastSeen ?? 'Offline';
  }

  const handleHeaderClick = () => {
    if (isGroup) {
      setIsGroupInfoOpen(true);
    }
  };

  return (
    <>
      <header className="h-16 px-4 bg-main border-b border-border flex items-center justify-between shrink-0 select-none">
        <div className="flex items-center gap-3">
          {/* Mobile Back Button */}
          <button
            onClick={onBackMobile}
            className="md:hidden p-1.5 -ml-1 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors"
            title="Back to conversations"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>

          {/* Avatar & Title Clickable Area */}
          <div
            onClick={handleHeaderClick}
            className={`flex items-center gap-3 ${
              isGroup ? 'cursor-pointer hover:opacity-85 transition-opacity' : ''
            }`}
            title={isGroup ? 'Click to view group info and members' : undefined}
          >
            <div className="relative">
              {avatar ? (
                <img
                  src={avatar}
                  alt={displayName}
                  className="w-10 h-10 rounded-full object-cover border border-border/50"
                />
              ) : (
                <div className="w-10 h-10 rounded-full bg-accent text-white font-semibold flex items-center justify-center text-sm shadow-xs">
                  {getInitials(displayName)}
                </div>
              )}

              {(conversation.isOnline ?? false) && !isGroup && (
                <span className="absolute bottom-0 right-0 w-3 h-3 bg-online-indicator rounded-full border-2 border-main" />
              )}
            </div>

            <div>
              <h2 className="text-sm font-semibold text-primary leading-tight flex items-center gap-1.5">
                {displayName}
              </h2>
              <p className="text-xs text-secondary">{statusText}</p>
            </div>
          </div>
        </div>

        {/* Action Icons */}
        <div className="flex items-center gap-1">
          <button
            title="Voice Call (Coming Soon)"
            className="p-2 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors cursor-not-allowed"
            disabled
          >
            <Phone className="w-4 h-4 opacity-70" />
          </button>

          <button
            title="Video Call (Coming Soon)"
            className="p-2 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors cursor-not-allowed"
            disabled
          >
            <Video className="w-4 h-4 opacity-70" />
          </button>

          <button
            onClick={() => isGroup && setIsGroupInfoOpen(true)}
            title={isGroup ? 'Group Info & Settings' : 'More Options'}
            className="p-2 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
        </div>
      </header>

      {isGroup && !isNaN(convIdNum) && (
        <GroupInfoModal
          conversationId={convIdNum}
          isOpen={isGroupInfoOpen}
          onClose={() => setIsGroupInfoOpen(false)}
        />
      )}
    </>
  );
};

