'use client';

import React from 'react';
import { useParams, useRouter } from 'next/navigation';
import { Loader2, AlertCircle, ArrowLeft } from 'lucide-react';
import { MockMessage } from '@/lib/mock-data';
import { ChatHeader, HeaderConversation } from '@/components/chat/ChatHeader';
import { MessageList } from '@/components/chat/MessageList';
import { TypingIndicator } from '@/components/chat/TypingIndicator';
import { ChatInput } from '@/components/chat/ChatInput';
import { useConversationDetail } from '@/hooks/useConversationDetail';
import { useMessages, useSendMessage, useTyping } from '@/hooks/useMessages';
import { useAuthStore } from '@/store/auth-store';
import { ParticipantSummary, MessageResponse } from '@/lib/api-client';

function formatMessagesForDisplay(
  rawMessages: MessageResponse[] | undefined,
  currentUserId: number | undefined,
  participants: ParticipantSummary[]
): MockMessage[] {
  if (!rawMessages) return [];

  const participantMap = new Map<number, ParticipantSummary>();
  participants.forEach((p) => participantMap.set(p.user_id, p));

  const result: MockMessage[] = [];
  let lastDateStr = '';

  rawMessages.forEach((msg) => {
    const dateObj = new Date(msg.created_at);
    const timestamp = isNaN(dateObj.getTime())
      ? 'Just now'
      : dateObj.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    let dateLabel: string | undefined = undefined;
    if (!isNaN(dateObj.getTime())) {
      const today = new Date();
      const yesterday = new Date(today);
      yesterday.setDate(yesterday.getDate() - 1);

      const msgDateString = dateObj.toDateString();
      if (msgDateString !== lastDateStr) {
        lastDateStr = msgDateString;
        if (msgDateString === today.toDateString()) {
          dateLabel = 'Today';
        } else if (msgDateString === yesterday.toDateString()) {
          dateLabel = 'Yesterday';
        } else {
          dateLabel = dateObj.toLocaleDateString([], {
            month: 'short',
            day: 'numeric',
            year: dateObj.getFullYear() !== today.getFullYear() ? 'numeric' : undefined,
          });
        }
      }
    }

    const sender = participantMap.get(msg.sender_id);
    const isOwn = msg.sender_id === currentUserId;

    result.push({
      id: msg.client_temp_id ? `${msg.id}-${msg.client_temp_id}` : msg.id,
      conversationId: msg.conversation_id,
      senderId: msg.sender_id,
      senderName: isOwn ? 'You' : sender?.display_name || `User ${msg.sender_id}`,
      senderAvatarUrl: sender?.avatar_url || undefined,
      content: msg.content,
      timestamp: timestamp || 'Just now',
      dateLabel,
      isOwnMessage: isOwn,
      status: msg.status,
    });
  });

  return result;
}

export default function ConversationPage() {
  const params = useParams();
  const router = useRouter();
  const currentUser = useAuthStore((state) => state.user);

  const idStr = typeof params?.id === 'string' ? params.id : '';
  const idNum = parseInt(idStr, 10);

  const {
    data: detail,
    isLoading: isDetailLoading,
    isError,
    error,
  } = useConversationDetail(idNum);

  const { data: restMessages, isLoading: isMessagesLoading } = useMessages(idNum);
  const { sendMessage } = useSendMessage(idNum);
  const { typingUsers, sendTypingStart, sendTypingStop } = useTyping(idNum);

  const handleBackMobile = () => {
    router.push('/');
  };

  if (isDetailLoading || (isMessagesLoading && !restMessages)) {
    return (
      <div className="flex flex-col h-full w-full bg-main items-center justify-center text-secondary gap-2 select-none">
        <Loader2 className="w-6 h-6 animate-spin text-accent" />
        <span className="text-sm font-medium">Loading conversation...</span>
      </div>
    );
  }

  if (isError || !detail) {
    return (
      <div className="flex flex-col h-full w-full bg-main items-center justify-center p-6 text-center select-none">
        <div className="w-12 h-12 rounded-full bg-red-500/10 text-red-500 flex items-center justify-center mb-3">
          <AlertCircle className="w-6 h-6" />
        </div>
        <h3 className="text-base font-bold text-primary mb-1">
          Conversation Unavailable
        </h3>
        <p className="text-xs text-secondary max-w-sm mb-4">
          {error?.message ||
            "This conversation could not be found or you don't have permission to view it."}
        </p>
        <button
          onClick={handleBackMobile}
          className="px-4 py-2 bg-sidebar border border-border hover:bg-border/40 rounded-xl text-xs font-semibold text-primary transition-colors flex items-center gap-1.5 shadow-xs"
        >
          <ArrowLeft className="w-4 h-4" /> Return to conversations
        </button>
      </div>
    );
  }

  const isDirect =
    detail.type === 'DIRECT' || detail.type.toLowerCase() === 'direct';
  const otherParticipant = detail.participants.find(
    (p) => p.user_id !== currentUser?.id
  ) ?? detail.participants[0];

  const convName = isDirect
    ? detail.name || otherParticipant?.display_name || 'Direct Chat'
    : detail.name || 'Group Chat';

  const convAvatar = isDirect
    ? detail.avatar_url || otherParticipant?.avatar_url
    : detail.avatar_url;

  const isOnline = isDirect ? (otherParticipant?.is_online ?? false) : false;

  const headerConv: HeaderConversation = {
    id: detail.id,
    name: convName,
    avatarUrl: convAvatar,
    type: detail.type,
    isOnline,
    memberCount: detail.participants.length,
    participants: detail.participants,
  };

  const displayMessages = formatMessagesForDisplay(
    restMessages,
    currentUser?.id,
    detail.participants
  );

  const activeTypingNames = detail.participants
    .filter((p) => typingUsers.includes(p.user_id) && p.user_id !== currentUser?.id)
    .map((p) => p.display_name)
    .join(', ');

  const handleSendMessage = (content: string) => {
    sendMessage(content);
    sendTypingStop();
  };

  const handleTypingChange = (isTyping: boolean) => {
    if (isTyping) {
      sendTypingStart();
    } else {
      sendTypingStop();
    }
  };

  return (
    <div className="flex flex-col h-full w-full bg-main select-text overflow-hidden">
      {/* Header */}
      <ChatHeader
        conversation={headerConv}
        onBackMobile={handleBackMobile}
      />

      {/* Message Stream */}
      <div className="flex-1 flex flex-col min-h-0 bg-main overflow-hidden relative">
        <MessageList
          messages={displayMessages}
          isGroupChat={!isDirect}
        />

        {/* Live WebSocket Typing Indicator */}
        {activeTypingNames && (
          <TypingIndicator senderName={activeTypingNames} />
        )}
      </div>

      {/* Footer Chat Input */}
      <ChatInput
        onSendMessage={handleSendMessage}
        onTypingChange={handleTypingChange}
      />
    </div>
  );
}
