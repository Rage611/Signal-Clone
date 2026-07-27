'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ShieldCheck, User, Lock, Loader2, AlertCircle } from 'lucide-react';
import { login, getCurrentUser, ApiError } from '@/lib/api-client';
import { useAuthStore } from '@/store/auth-store';

export default function LoginPage() {
  const router = useRouter();

  const [phoneOrUsername, setPhoneOrUsername] = useState('');
  const [password, setPassword] = useState('');

  const [apiError, setApiError] = useState<string | null>(null);
  const [isUnverified, setIsUnverified] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiError(null);
    setIsUnverified(false);

    if (!phoneOrUsername.trim() || !password) {
      setApiError('Please enter both your username/phone and password.');
      return;
    }

    setIsLoading(true);

    try {
      // 1. Call login API
      const tokenRes = await login({
        phone_or_username: phoneOrUsername.trim(),
        password,
      });

      // 2. Fetch full public profile
      const user = await getCurrentUser(tokenRes.access_token);

      // 3. Update Zustand auth store
      useAuthStore.getState().setAuth(tokenRes.access_token, user);

      // 4. Redirect to chat shell
      router.replace('/');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setApiError('Incorrect username or password');
        } else if (err.status === 403) {
          setIsUnverified(true);
          setApiError('Please verify your account first');
        } else {
          setApiError(err.detail || 'Login failed. Please try again.');
        }
      } else {
        setApiError('An unexpected error occurred. Please try again.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="bg-main border border-border rounded-2xl p-8 shadow-md select-none">
      {/* Header */}
      <div className="flex flex-col items-center text-center mb-6">
        <div className="w-14 h-14 rounded-full bg-accent flex items-center justify-center text-white mb-3 shadow-sm">
          <ShieldCheck className="w-8 h-8" />
        </div>
        <h1 className="text-2xl font-bold text-primary tracking-tight">Welcome to Signal</h1>
        <p className="text-sm text-secondary mt-1">
          Enter your credentials to sign in
        </p>
      </div>

      {/* Error Alert */}
      {apiError && (
        <div className="mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs font-medium flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <div className="flex-1">
            <p>{apiError}</p>
            {isUnverified && (
              <Link
                href="/register"
                className="inline-block mt-1 text-accent font-semibold underline hover:text-accent/90"
              >
                Go to verification page &rarr;
              </Link>
            )}
          </div>
        </div>
      )}

      {/* Form */}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-primary mb-1.5 uppercase tracking-wider">
            Phone or Username
          </label>
          <div className="relative flex items-center">
            <User className="w-4 h-4 absolute left-3.5 text-secondary pointer-events-none" />
            <input
              type="text"
              required
              value={phoneOrUsername}
              onChange={(e) => setPhoneOrUsername(e.target.value)}
              placeholder="e.g. +1234567890 or alice"
              className="w-full bg-sidebar border border-border rounded-xl pl-10 pr-3 py-2.5 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-primary mb-1.5 uppercase tracking-wider">
            Password
          </label>
          <div className="relative flex items-center">
            <Lock className="w-4 h-4 absolute left-3.5 text-secondary pointer-events-none" />
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full bg-sidebar border border-border rounded-xl pl-10 pr-3 py-2.5 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={isLoading}
          className="w-full bg-accent text-white font-semibold text-sm rounded-xl py-3 mt-2 hover:bg-accent/90 transition-colors shadow-xs active:scale-[0.99] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
        >
          {isLoading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" /> Signing In...
            </>
          ) : (
            'Sign In'
          )}
        </button>
      </form>

      {/* Footer Switch Link */}
      <div className="mt-6 text-center text-xs text-secondary border-t border-border/50 pt-4">
        Don&apos;t have an account?{' '}
        <Link href="/register" className="font-semibold text-accent hover:underline ml-0.5">
          Create one now
        </Link>
      </div>
    </div>
  );
}
