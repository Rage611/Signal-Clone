'use client';

import React from 'react';

interface TypingIndicatorProps {
  senderName?: string;
}

export const TypingIndicator: React.FC<TypingIndicatorProps> = ({
  senderName = 'Alice',
}) => {
  return (
    <div className="flex flex-col items-start mt-2 mb-2 ml-4">
      {senderName && (
        <span className="text-xs text-secondary mb-1 ml-1 font-medium">
          {senderName} is typing...
        </span>
      )}
      <div className="bg-bubble-received px-4 py-2.5 rounded-2xl rounded-bl-xs flex items-center gap-1.5 shadow-2xs">
        <span className="w-2 h-2 rounded-full bg-text-secondary animate-bounce [animation-delay:-0.3s]" />
        <span className="w-2 h-2 rounded-full bg-text-secondary animate-bounce [animation-delay:-0.15s]" />
        <span className="w-2 h-2 rounded-full bg-text-secondary animate-bounce" />
      </div>
    </div>
  );
};
