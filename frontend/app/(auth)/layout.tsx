'use client';

import React, { useEffect } from 'react';
import { useAuthStore } from '@/store/auth-store';
import { usePathname, useRouter } from 'next/navigation';

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = useAuthStore((state) => state.user);
  const isLoading = useAuthStore((state) => state.isLoading);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (user && !isLoading && pathname !== '/') {
      router.replace('/');
    }
  }, [user, isLoading]);

  if (user) {
    return null;
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-4 bg-sidebar text-primary transition-colors">
      <div className="w-full max-w-md">
        {children}
      </div>
    </div>
  );
}
