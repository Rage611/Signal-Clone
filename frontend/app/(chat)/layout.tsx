'use client';

import React, { useState, useEffect } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { useAuthStore } from '@/store/auth-store';
import { ConversationList } from '@/components/sidebar/ConversationList';

export default function ChatLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const isLoading = useAuthStore((state) => state.isLoading);
  const [isDarkMode, setIsDarkMode] = useState(false);

  // Protected route check: only redirect if not loading and user is null
  useEffect(() => {
    if (!user && !isLoading && pathname !== '/login') {
      router.replace('/login');
    }
  }, [user, isLoading]);

  // Sync dark mode state with document.documentElement class
  useEffect(() => {
    if (isDarkMode) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [isDarkMode]);

  const toggleDarkMode = () => {
    setIsDarkMode((prev) => !prev);
  };

  // Determine active conversation ID from route e.g. /conversations/1
  const match = pathname ? pathname.match(/\/conversations\/([^/]+)/) : null;
  const activeConversationId = match ? match[1] : undefined;

  const handleSelectConversation = (id: string) => {
    router.push(`/conversations/${id}`);
  };

  if (!user) {
    return null;
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-main text-primary">
      {/* Sidebar Slot - Full width on mobile when no conversation active; 320px on desktop */}
      <div
        className={`${
          activeConversationId ? 'hidden md:flex' : 'flex'
        } w-full md:w-[320px] shrink-0 h-full`}
      >
        <ConversationList
          selectedId={activeConversationId}
          onSelectConversation={handleSelectConversation}
          isDarkMode={isDarkMode}
          onToggleDarkMode={toggleDarkMode}
        />
      </div>

      {/* Main Chat Slot - Full width on mobile when conversation is active; flex-1 on desktop */}
      <main
        className={`${
          activeConversationId ? 'flex' : 'hidden md:flex'
        } flex-1 flex-col h-full min-w-0 bg-main relative`}
      >
        {children}
      </main>
    </div>
  );
}
