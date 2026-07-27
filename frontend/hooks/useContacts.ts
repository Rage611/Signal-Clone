'use client';

import { useQuery } from '@tanstack/react-query';
import { getContacts, ContactResponse } from '@/lib/api-client';
import { useAuthStore } from '@/store/auth-store';

export function useContacts(search?: string) {
  const accessToken = useAuthStore((state) => state.accessToken);

  return useQuery<ContactResponse[], Error>({
    queryKey: ['contacts', search ?? ''],
    queryFn: () => getContacts(search),
    enabled: !!accessToken,
  });
}
