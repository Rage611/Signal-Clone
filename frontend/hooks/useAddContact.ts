'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { addContact, ContactResponse } from '@/lib/api-client';

export function useAddContact() {
  const queryClient = useQueryClient();

  return useMutation<ContactResponse, Error, string>({
    mutationFn: (phoneOrUsername) => addContact(phoneOrUsername),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['contacts'] });
    },
  });
}
