'use client';

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { MessageSquare, X } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { wsClient, MessageNewPayload } from '@/lib/ws-client';
import { useAuthStore } from '@/store/auth-store';
import { useSettingsStore } from '@/store/settings-store';
import { ConversationListItem } from '@/lib/api-client';

interface ToastItem {
  id: string;
  conversationId: number;
  title: string;
  body: string;
  avatarUrl?: string | null;
  timestamp: string;
}

const getInitials = (name: string) => {
  if (!name || !name.trim()) return '?';
  const parts = name.trim().split(' ');
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
};

const playBeep = () => {
  try {
    const ctx = new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
    osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.1); // A5
    gain.gain.setValueAtTime(0.15, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.2);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.2);
  } catch {
    // Ignore audio play errors if browser autoplay policy blocks it
  }
};

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const router = useRouter();
  const queryClient = useQueryClient();
  const currentUserId = useAuthStore((state) => state.user?.id);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  useEffect(() => {
    if (!currentUserId) return;

    const unsubNew = wsClient.on('MESSAGE_NEW', (payload: MessageNewPayload) => {
      if (payload.sender_id === currentUserId) return;

      const { enableToasts, enableSounds } = useSettingsStore.getState();
      if (!enableToasts) return;

      const currentPath = typeof window !== 'undefined' ? window.location.pathname : '';
      const isViewingConv = currentPath === `/conversations/${payload.conversation_id}` && !document.hidden;
      if (isViewingConv) return;

      // Play audio alert
      if (enableSounds) {
        playBeep();
      }

      // Look up conversation / sender info from cache
      const convs = queryClient.getQueryData<ConversationListItem[]>(['conversations', '']);
      const conv = convs?.find((c) => c.id === payload.conversation_id);
      const senderTitle = conv?.name || `New Message (#${payload.conversation_id})`;

      const newToast: ToastItem = {
        id: `toast-${Date.now()}-${Math.random()}`,
        conversationId: payload.conversation_id,
        title: senderTitle,
        body: payload.content,
        avatarUrl: conv?.avatar_url,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      setToasts((prev) => [newToast, ...prev].slice(0, 3)); // Max 3 toasts shown

      // Auto dismiss after 4.5 seconds
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== newToast.id));
      }, 4500);
    });

    return () => {
      unsubNew();
    };
  }, [currentUserId, queryClient]);

  const handleToastClick = (conversationId: number, toastId: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== toastId));
    router.push(`/conversations/${conversationId}`);
  };

  const dismissToast = (e: React.MouseEvent, toastId: string) => {
    e.stopPropagation();
    setToasts((prev) => prev.filter((t) => t.id !== toastId));
  };

  return (
    <>
      {children}

      {/* Floating Toast Container */}
      <div className="fixed top-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 md:px-0">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            onClick={() => handleToastClick(toast.conversationId, toast.id)}
            className="pointer-events-auto bg-sidebar border border-border/80 rounded-2xl p-3.5 shadow-2xl flex items-start gap-3 cursor-pointer hover:scale-[1.02] transition-all select-none animate-in slide-in-from-top-2 duration-300 group"
          >
            {/* Avatar */}
            <div className="relative shrink-0 mt-0.5">
              {toast.avatarUrl ? (
                <img
                  src={toast.avatarUrl}
                  alt={toast.title}
                  className="w-10 h-10 rounded-full object-cover border border-border/50"
                />
              ) : (
                <div className="w-10 h-10 rounded-full bg-accent text-white font-bold flex items-center justify-center text-xs shadow-md">
                  {getInitials(toast.title)}
                </div>
              )}
              <span className="w-3 h-3 rounded-full bg-online-indicator absolute -bottom-0.5 -right-0.5 border-2 border-sidebar" />
            </div>

            {/* Content */}
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-xs font-bold text-primary truncate flex items-center gap-1">
                  <MessageSquare className="w-3 h-3 text-accent shrink-0" />
                  {toast.title}
                </h4>
                <span className="text-[10px] text-secondary shrink-0">{toast.timestamp}</span>
              </div>
              <p className="text-xs text-secondary line-clamp-2 mt-0.5 leading-relaxed">
                {toast.body}
              </p>
            </div>

            {/* Close Button */}
            <button
              onClick={(e) => dismissToast(e, toast.id)}
              className="p-1 text-secondary hover:text-primary rounded-full hover:bg-border/40 transition-colors opacity-70 group-hover:opacity-100 shrink-0 -mt-1 -mr-1"
              title="Dismiss"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </>
  );
};
