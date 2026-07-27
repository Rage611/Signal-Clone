'use client';

import React, { useEffect, useState } from 'react';
import { useAuthStore } from '@/store/auth-store';
import { ShieldCheck } from 'lucide-react';
import { wsClient } from '@/lib/ws-client';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [hasBootstrapped, setHasBootstrapped] = useState(false);
  const accessToken = useAuthStore((state) => state.accessToken);

  useEffect(() => {
    let isMounted = true;
    async function bootstrap() {
      await useAuthStore.getState().tryRefresh();
      if (isMounted) {
        setHasBootstrapped(true);
      }
    }
    bootstrap();
    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    if (accessToken) {
      wsClient.connect(accessToken);
    } else {
      wsClient.disconnect();
    }
  }, [accessToken]);

  if (!hasBootstrapped) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-sidebar text-primary select-none">
        <div className="flex flex-col items-center gap-3">
          <div className="w-12 h-12 rounded-full bg-accent flex items-center justify-center text-white animate-pulse shadow-md">
            <ShieldCheck className="w-7 h-7" />
          </div>
          <p className="text-sm font-medium text-secondary">Loading Signal...</p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
