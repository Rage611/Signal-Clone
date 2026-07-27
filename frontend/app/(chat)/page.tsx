'use client';

import React from 'react';
import { MessageSquare } from 'lucide-react';

export default function DefaultChatPage() {
  return (
    <div className="hidden md:flex flex-col items-center justify-center h-full w-full bg-main p-8 text-center select-none">
      <div className="w-16 h-16 rounded-full bg-border/40 flex items-center justify-center text-secondary mb-4 shadow-2xs">
        <MessageSquare className="w-8 h-8 text-secondary" />
      </div>
      <h2 className="text-xl font-bold text-primary mb-1">Signal for Web</h2>
      <p className="text-sm text-secondary max-w-sm leading-relaxed">
        Select a conversation to start messaging
      </p>
    </div>
  );
}
