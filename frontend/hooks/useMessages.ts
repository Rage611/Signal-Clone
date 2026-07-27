'use client';

import { useEffect, useState, useCallback, useRef } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getMessages, sendMessageRest, MessageResponse } from '@/lib/api-client';
import { wsClient, MessageNewPayload, MessageAckPayload, MessageStatusPayload } from '@/lib/ws-client';
import { useAuthStore } from '@/store/auth-store';

export function useMessages(conversationId: number) {
  const queryClient = useQueryClient();
  const currentUserId = useAuthStore((state) => state.user?.id);
  const queryKey = ['messages', conversationId];
  const lastAutoReadRef = useRef<number | null>(null);

  const query = useQuery<MessageResponse[], Error>({
    queryKey,
    queryFn: () => getMessages(conversationId),
    enabled: !!conversationId && !!currentUserId,
    refetchOnWindowFocus: false,
  });

  // Automatically mark incoming messages as READ once per conversation load/update.
  useEffect(() => {
    if (!query.data || query.data.length === 0 || !currentUserId) return;

    const incomingMsgs = query.data
      .filter((m) => m.sender_id !== currentUserId && m.status !== 'read' && m.id > 0)
      .sort((a, b) => a.id - b.id);

    if (incomingMsgs.length === 0) return;

    const maxId = incomingMsgs[incomingMsgs.length - 1].id;
    if (maxId > 0 && lastAutoReadRef.current !== maxId && wsClient.isConnected()) {
      lastAutoReadRef.current = maxId;
      wsClient.sendMessageRead(conversationId, maxId);
    }
  }, [query.data, conversationId, currentUserId]);


  // Subscribe to real-time WebSocket events for this conversation
  useEffect(() => {
    if (!conversationId || !currentUserId) return;

    const unsubNew = wsClient.on('MESSAGE_NEW', (payload: MessageNewPayload) => {
      if (payload.conversation_id === conversationId) {
        queryClient.setQueryData<MessageResponse[]>(queryKey, (old = []) => {
          // Check if we already have this message (by id or temp_id)
          const exists = old.some(
            (m) => m.id === payload.id || (payload.client_temp_id && m.client_temp_id === payload.client_temp_id)
          );
          if (exists) {
            return old.map((m) => {
              if (payload.client_temp_id && m.client_temp_id === payload.client_temp_id) {
                return {
                  ...m,
                  id: payload.id,
                  created_at: payload.created_at,
                  status: payload.sender_id === currentUserId ? 'sent' : 'delivered',
                  client_temp_id: null,
                };
              }
              return m;
            });
          }

          const newMsg: MessageResponse = {
            id: payload.id,
            conversation_id: payload.conversation_id,
            sender_id: payload.sender_id,
            content: payload.content,
            created_at: payload.created_at,
            status: payload.sender_id === currentUserId ? 'sent' : 'delivered',
            client_temp_id: null,
          };
          return [...old, newMsg];
        });

        queryClient.invalidateQueries({ queryKey: ['conversations'] });

        // If message is from someone else, mark read immediately.
        if (payload.sender_id !== currentUserId && payload.id > 0) {
          lastAutoReadRef.current = payload.id;
          wsClient.sendMessageRead(conversationId, payload.id);
        }
      }
    });

    const unsubAck = wsClient.on('MESSAGE_ACK', (payload: MessageAckPayload) => {
      queryClient.setQueryData<MessageResponse[]>(queryKey, (old = []) => {
        return old.map((m) => {
          if (m.client_temp_id === payload.client_temp_id) {
            return {
              ...m,
              id: payload.message_id,
              created_at: payload.created_at,
              status: m.status === 'sending' ? 'sent' : m.status,
              client_temp_id: null,
            };
          }
          return m;
        });
      });
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    });

    const unsubStatus = wsClient.on('MESSAGE_STATUS', (payload: MessageStatusPayload) => {
      queryClient.setQueryData<MessageResponse[]>(queryKey, (old = []) => {
        return old.map((m) => {
          // Only update status for messages sent by current user up to the receipt cursor
          if (m.sender_id === currentUserId && m.id <= payload.message_id && m.id > 0) {
            if (payload.status === 'read' && m.status !== 'read') {
              return { ...m, status: 'read' };
            }
            if (payload.status === 'delivered' && (m.status === 'sent' || m.status === 'sending')) {
              return { ...m, status: 'delivered' };
            }
          }
          return m;
        });
      });
    });

    return () => {
      unsubNew();
      unsubAck();
      unsubStatus();
    };
  }, [conversationId, currentUserId, queryClient]);

  return query;
}

export function useSendMessage(conversationId: number) {
  const queryClient = useQueryClient();
  const currentUserId = useAuthStore((state) => state.user?.id);

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim() || !conversationId || !currentUserId) return;

      const tempId = `temp-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`;
      const optimisticMsg: MessageResponse = {
        id: -Date.now(),
        conversation_id: conversationId,
        sender_id: currentUserId,
        content,
        created_at: new Date().toISOString(),
        status: 'sending',
        client_temp_id: tempId,
      };

      // 1. Optimistic update
      queryClient.setQueryData<MessageResponse[]>(['messages', conversationId], (old = []) => [...old, optimisticMsg]);

      // 2. Send via WS if connected, else REST fallback
      if (wsClient.isConnected()) {
        wsClient.sendMessage(conversationId, content, tempId);
      } else {
        try {
          const res = await sendMessageRest(conversationId, content, tempId);
          queryClient.setQueryData<MessageResponse[]>(['messages', conversationId], (old = []) =>
            old.map((m) => (m.client_temp_id === tempId ? res : m))
          );
          queryClient.invalidateQueries({ queryKey: ['conversations'] });
        } catch (err) {
          console.error('Failed to send message via REST fallback:', err);
          // Mark as failed in UI if needed, or remove
          queryClient.setQueryData<MessageResponse[]>(['messages', conversationId], (old = []) =>
            old.filter((m) => m.client_temp_id !== tempId)
          );
        }
      }
    },
    [conversationId, currentUserId, queryClient]
  );

  return { sendMessage };
}

export function useTyping(conversationId: number) {
  const [typingUsers, setTypingUsers] = useState<Set<number>>(new Set());
  const timeoutsRef = useRef<Map<number, NodeJS.Timeout>>(new Map());

  useEffect(() => {
    const unsubStart = wsClient.on('TYPING_START', (payload: { conversation_id: number; user_id?: number }) => {
      if (payload.conversation_id === conversationId && payload.user_id) {
        const uid = payload.user_id;
        setTypingUsers((prev) => new Set(prev).add(uid));

        // Auto clear after 4s if stop is missed
        if (timeoutsRef.current.has(uid)) {
          clearTimeout(timeoutsRef.current.get(uid)!);
        }
        const t = setTimeout(() => {
          setTypingUsers((prev) => {
            const next = new Set(prev);
            next.delete(uid);
            return next;
          });
        }, 4000);
        timeoutsRef.current.set(uid, t);
      }
    });

    const unsubStop = wsClient.on('TYPING_STOP', (payload: { conversation_id: number; user_id?: number }) => {
      if (payload.conversation_id === conversationId && payload.user_id) {
        const uid = payload.user_id;
        if (timeoutsRef.current.has(uid)) {
          clearTimeout(timeoutsRef.current.get(uid)!);
          timeoutsRef.current.delete(uid);
        }
        setTypingUsers((prev) => {
          const next = new Set(prev);
          next.delete(uid);
          return next;
        });
      }
    });

    const activeTimeouts = timeoutsRef.current;
    return () => {
      unsubStart();
      unsubStop();
      activeTimeouts.forEach((t) => clearTimeout(t));
      activeTimeouts.clear();
    };
  }, [conversationId]);

  const sendTypingStart = useCallback(() => wsClient.sendTypingStart(conversationId), [conversationId]);
  const sendTypingStop = useCallback(() => wsClient.sendTypingStop(conversationId), [conversationId]);

  return {
    typingUsers: Array.from(typingUsers),
    sendTypingStart,
    sendTypingStop,
  };
}
