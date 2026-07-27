'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { createConversation, ConversationDetail } from '@/lib/api-client';

export function useCreateConversation() {
  const queryClient = useQueryClient();

  return useMutation<
    ConversationDetail,
    Error,
    { type: 'direct' | 'group' | 'DIRECT' | 'GROUP'; name?: string; participant_user_ids: number[] }
  >({
    mutationFn: (payload) => createConversation(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    },
  });
}
