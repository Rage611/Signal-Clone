'use client';

import React from 'react';
import { Check, CheckCheck, Loader2 } from 'lucide-react';

interface MessageBubbleProps {
  content: string;
  timestamp: string;
  isOwnMessage: boolean;
  status?: 'sending' | 'sent' | 'delivered' | 'read';
  isGroupedWithPrevious?: boolean;
  showSenderName?: boolean;
  senderName?: string;
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({
  content,
  timestamp,
  isOwnMessage,
  status = 'sent',
  isGroupedWithPrevious = false,
  showSenderName = false,
  senderName,
}) => {
  const roundedCorners = isOwnMessage
    ? isGroupedWithPrevious
      ? 'rounded-2xl rounded-tr-md'
      : 'rounded-2xl rounded-br-xs'
    : isGroupedWithPrevious
    ? 'rounded-2xl rounded-tl-md'
    : 'rounded-2xl rounded-bl-xs';

  return (
    <div
      className={`flex flex-col ${
        isOwnMessage ? 'items-end' : 'items-start'
      } ${isGroupedWithPrevious ? 'mt-1' : 'mt-3.5'}`}
    >
      {!isOwnMessage && showSenderName && senderName && !isGroupedWithPrevious && (
        <span className="text-xs font-semibold text-accent mb-1 ml-1 select-none">
          {senderName}
        </span>
      )}

      <div
        className={`max-w-[78%] md:max-w-[65%] px-3.5 py-2 text-sm shadow-2xs transition-all ${roundedCorners} ${
          isOwnMessage
            ? 'bg-bubble-sent text-white'
            : 'bg-bubble-received text-primary'
        }`}
      >
        <p className="whitespace-pre-wrap break-words leading-relaxed">
          {content}
        </p>

        <div
          className={`flex items-center justify-end gap-1 text-[10px] mt-1 select-none ${
            isOwnMessage ? 'text-white/80' : 'text-secondary'
          }`}
        >
          <span>{timestamp}</span>

          {isOwnMessage && (
            <span className="inline-flex items-center ml-0.5" title={`Status: ${status}`}>
              {status === 'sending' && <Loader2 className="w-3 h-3 text-white/70 animate-spin" />}
              {status === 'sent' && <Check className="w-3 h-3 text-white/90" />}
              {status === 'delivered' && <CheckCheck className="w-3.5 h-3.5 text-white/70" />}
              {status === 'read' && (
                <CheckCheck className="w-3.5 h-3.5 text-sky-300 font-extrabold drop-shadow-sm" />
              )}
            </span>
          )}
        </div>
      </div>
    </div>
  );
};

