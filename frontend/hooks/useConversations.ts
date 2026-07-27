'use client';

import { useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getConversations, ConversationListItem } from '@/lib/api-client';
import { useAuthStore } from '@/store/auth-store';
import { wsClient } from '@/lib/ws-client';

export function useConversations(search?: string) {
  const accessToken = useAuthStore((state) => state.accessToken);
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!accessToken) return;
    const unsubPresence = wsClient.on('PRESENCE_UPDATE', () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      queryClient.invalidateQueries({ queryKey: ['contacts'] });
    });
    const unsubNew = wsClient.on('MESSAGE_NEW', () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    });
    const unsubRead = wsClient.on('MESSAGE_STATUS', () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    });
    const unsubRoleChange = wsClient.on('PARTICIPANT_ROLE_CHANGED', () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      queryClient.invalidateQueries({ queryKey: ['conversation'] });
    });

    return () => {
      unsubPresence();
      unsubNew();
      unsubRead();
      unsubRoleChange();
    };
  }, [accessToken, queryClient]);

  return useQuery<ConversationListItem[], Error>({
    queryKey: ['conversations', search ?? ''],
    queryFn: () => getConversations(search),
    enabled: !!accessToken,
  });
}

