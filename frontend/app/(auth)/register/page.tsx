'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ShieldCheck, User, Lock, Smile, KeyRound, CheckCircle2, Loader2 } from 'lucide-react';
import { register, verifyOtp, ApiError } from '@/lib/api-client';

export default function RegisterPage() {
  const router = useRouter();

  // Registration step: 'register' | 'otp'
  const [step, setStep] = useState<'register' | 'otp'>('register');

  // Form inputs
  const [phoneOrUsername, setPhoneOrUsername] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [otp, setOtp] = useState('');

  // Validation & Error states
  const [inlineError, setInlineError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  // 1. Submit Registration Form
  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setInlineError(null);
    setApiError(null);

    // Client-side validation
    if (!phoneOrUsername.trim() || !displayName.trim() || !password) {
      setInlineError('All fields are required.');
      return;
    }
    if (password.length < 6) {
      setInlineError('Password must be at least 6 characters.');
      return;
    }

    setIsLoading(true);
    try {
      await register({
        phone_or_username: phoneOrUsername.trim(),
        display_name: displayName.trim(),
        password,
      });
      // Transition to OTP step on success
      setStep('otp');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        if (err.status === 409) {
          setApiError('This username is already taken');
        } else {
          setApiError(err.detail || 'Registration failed. Please try again.');
        }
      } else {
        setApiError('An unexpected error occurred. Please try again.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  // 2. Submit OTP Verification Form
  const handleOtpSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setInlineError(null);
    setApiError(null);

    if (!otp.trim()) {
      setInlineError('Please enter the OTP verification code.');
      return;
    }

    setIsLoading(true);
    try {
      await verifyOtp({
        phone_or_username: phoneOrUsername.trim(),
        otp: otp.trim(),
      });
      setSuccessMessage('Account verified successfully! Redirecting to login...');
      setTimeout(() => {
        router.push('/login');
      }, 1500);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        if (err.status === 400) {
          setApiError('Incorrect code, please try again');
        } else {
          setApiError(err.detail || 'Verification failed. Please try again.');
        }
      } else {
        setApiError('An unexpected error occurred during verification.');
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
        <h1 className="text-2xl font-bold text-primary tracking-tight">
          {step === 'register' ? 'Create Signal Account' : 'Verify Account'}
        </h1>
        <p className="text-sm text-secondary mt-1">
          {step === 'register'
            ? 'Private, secure messaging for everyone'
            : 'Enter the code sent to verify your account'}
        </p>
      </div>

      {/* Global API / Success Alerts */}
      {apiError && (
        <div className="mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs font-medium text-center">
          {apiError}
        </div>
      )}

      {successMessage && (
        <div className="mb-4 p-3 rounded-xl bg-green-500/10 border border-green-500/30 text-green-500 text-xs font-medium text-center flex items-center justify-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          {successMessage}
        </div>
      )}

      {/* STEP 1: Registration Form */}
      {step === 'register' && (
        <form onSubmit={handleRegisterSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-primary mb-1.5 uppercase tracking-wider">
              Phone or Username
            </label>
            <div className="relative flex items-center">
              <User className="w-4 h-4 absolute left-3.5 text-secondary pointer-events-none" />
              <input
                type="text"
                value={phoneOrUsername}
                onChange={(e) => setPhoneOrUsername(e.target.value)}
                placeholder="e.g. +1234567890 or alice"
                className="w-full bg-sidebar border border-border rounded-xl pl-10 pr-3 py-2.5 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-primary mb-1.5 uppercase tracking-wider">
              Display Name
            </label>
            <div className="relative flex items-center">
              <Smile className="w-4 h-4 absolute left-3.5 text-secondary pointer-events-none" />
              <input
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Alice Smith"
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
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 6 characters"
                className="w-full bg-sidebar border border-border rounded-xl pl-10 pr-3 py-2.5 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
              />
            </div>
          </div>

          {/* Inline Validation Error */}
          {inlineError && (
            <p className="text-xs text-red-500 font-medium pl-1">{inlineError}</p>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="w-full bg-accent text-white font-semibold text-sm rounded-xl py-3 mt-2 hover:bg-accent/90 transition-colors shadow-xs active:scale-[0.99] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" /> Registering...
              </>
            ) : (
              'Register & Continue'
            )}
          </button>
        </form>
      )}

      {/* STEP 2: OTP Verification Form */}
      {step === 'otp' && (
        <form onSubmit={handleOtpSubmit} className="space-y-4">
          <div className="p-3 bg-accent/10 border border-accent/20 rounded-xl text-center">
            <p className="text-xs text-accent font-semibold">
              For this demo, use code: <span className="underline tracking-wider font-bold text-sm">123456</span>
            </p>
          </div>

          <div>
            <label className="block text-xs font-semibold text-primary mb-1.5 uppercase tracking-wider">
              Verification Code (OTP)
            </label>
            <div className="relative flex items-center">
              <KeyRound className="w-4 h-4 absolute left-3.5 text-secondary pointer-events-none" />
              <input
                type="text"
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
                placeholder="Enter 123456"
                maxLength={6}
                className="w-full bg-sidebar border border-border rounded-xl pl-10 pr-3 py-2.5 text-sm text-primary tracking-widest font-mono placeholder:tracking-normal placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
              />
            </div>
          </div>

          {/* Inline Validation Error */}
          {inlineError && (
            <p className="text-xs text-red-500 font-medium pl-1">{inlineError}</p>
          )}

          <button
            type="submit"
            disabled={isLoading || Boolean(successMessage)}
            className="w-full bg-accent text-white font-semibold text-sm rounded-xl py-3 mt-2 hover:bg-accent/90 transition-colors shadow-xs active:scale-[0.99] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" /> Verifying...
              </>
            ) : (
              'Verify & Activate'
            )}
          </button>

          <div className="text-center pt-2">
            <button
              type="button"
              onClick={() => setStep('register')}
              className="text-xs text-secondary hover:text-primary underline"
            >
              Back to registration
            </button>
          </div>
        </form>
      )}

      {/* Footer Switch Link */}
      <div className="mt-6 text-center text-xs text-secondary border-t border-border/50 pt-4">
        Already have an account?{' '}
        <Link href="/login" className="font-semibold text-accent hover:underline ml-0.5">
          Sign in
        </Link>
      </div>
    </div>
  );
}
