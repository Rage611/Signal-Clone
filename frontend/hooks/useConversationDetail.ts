'use client';

import { useQuery } from '@tanstack/react-query';
import { getConversationDetail, ConversationDetail } from '@/lib/api-client';
import { useAuthStore } from '@/store/auth-store';

export function useConversationDetail(id: number) {
  const accessToken = useAuthStore((state) => state.accessToken);

  return useQuery<ConversationDetail, Error>({
    queryKey: ['conversation', id],
    queryFn: () => getConversationDetail(id),
    enabled: !!accessToken && !isNaN(id) && id > 0,
  });
}
