'use client';

import React, { useEffect, useRef } from 'react';
import { MockMessage } from '@/lib/mock-data';
import { MessageBubble } from './MessageBubble';
import { Lock, MessageSquare } from 'lucide-react';

interface MessageListProps {
  messages: MockMessage[];
  isGroupChat?: boolean;
}

export const MessageList: React.FC<MessageListProps> = ({
  messages,
  isGroupChat = false,
}) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-1">
      {/* E2EE Security Banner */}
      <div className="flex justify-center my-4 select-none px-4">
        <div className="bg-sidebar border border-border/60 rounded-xl px-4 py-2.5 max-w-md flex items-center gap-2.5 shadow-2xs text-center">
          <div className="w-7 h-7 rounded-full bg-accent/10 text-accent flex items-center justify-center shrink-0">
            <Lock className="w-3.5 h-3.5" />
          </div>
          <p className="text-[11px] text-secondary leading-normal">
            Messages and calls are end-to-end encrypted. No one outside of this chat, not even Signal, can read or listen to them.
          </p>
        </div>
      </div>

      {messages.length === 0 && (
        <div className="flex flex-col items-center justify-center py-12 text-center text-secondary select-none">
          <div className="w-12 h-12 rounded-full bg-sidebar border border-border/60 flex items-center justify-center mb-3 text-secondary/60">
            <MessageSquare className="w-6 h-6" />
          </div>
          <p className="text-xs font-medium text-primary mb-0.5">No messages here yet</p>
          <p className="text-[11px] text-secondary max-w-xs">Send a message or tap the microphone to start the conversation!</p>
        </div>
      )}

      {messages.map((msg, index) => {
        const prevMsg = index > 0 ? messages[index - 1] : null;

        const isGroupedWithPrevious =
          Boolean(prevMsg) &&
          prevMsg?.senderId === msg.senderId &&
          !msg.dateLabel;

        return (
          <React.Fragment key={msg.id}>
            {msg.dateLabel && (
              <div className="flex items-center justify-center my-4 select-none">
                <span className="bg-border/50 text-secondary text-xs px-3 py-1 rounded-full border border-border/40 font-medium shadow-2xs">
                  {msg.dateLabel}
                </span>
              </div>
            )}

            <MessageBubble
              content={msg.content}
              timestamp={msg.timestamp}
              isOwnMessage={msg.isOwnMessage}
              status={msg.status}
              isGroupedWithPrevious={isGroupedWithPrevious}
              showSenderName={isGroupChat}
              senderName={msg.senderName}
            />
          </React.Fragment>
        );
      })}

      <div ref={bottomRef} />
    </div>
  );
};

