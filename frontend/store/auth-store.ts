/**
 * auth-store.ts — Zustand store for client-side auth state.
 *
 * Holds the access token and user profile in memory (not localStorage —
 * keeping the access token in memory is more XSS-safe; the refresh token
 * lives in an httpOnly cookie managed entirely by the server).
 *
 * Usage on app load:
 *   const { tryRefresh } = useAuthStore.getState();
 *   await tryRefresh();  // silently restore session if refresh cookie exists
 */
import { create } from 'zustand';
import type { UserPublic } from '@/lib/api-client';
import { refreshAccessToken, logout as apiLogout, getCurrentUser } from '@/lib/api-client';
import { logDebug } from '@/lib/logger';

interface AuthState {
  /** Short-lived JWT access token, kept in memory only. */
  accessToken: string | null;

  /** Public user profile — never contains password_hash or otp_code. */
  user: UserPublic | null;

  /** True while an async auth operation (tryRefresh, logout) is in progress. */
  isLoading: boolean;

  // -------------------------------------------------------------------------
  // Actions
  // -------------------------------------------------------------------------

  /** Set auth state after a successful login or token refresh. */
  setAuth: (accessToken: string, user: UserPublic) => void;

  /** Clear auth state (on logout or when refresh fails). */
  clearAuth: () => void;

  /**
   * Attempt a silent token refresh using the httpOnly refresh_token cookie.
   * Called on app load before rendering any protected routes.
   * Updates store on success, calls clearAuth on failure.
   */
  tryRefresh: () => Promise<void>;

  /**
   * Log out: clears the refresh cookie on the server, then clears local state.
   */
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: null,
  user: null,
  isLoading: false,

  setAuth: (accessToken, user) => {
    logDebug('store:setAuth', { user: user?.phone_or_username ?? null, hasToken: !!accessToken });
    set({ accessToken, user });
  },

  clearAuth: () => {
    logDebug('store:clearAuth');
    set({ accessToken: null, user: null });
  },

  tryRefresh: async () => {
    logDebug('store:tryRefresh:start');
    set({ isLoading: true });
    try {
      const tokenResponse = await refreshAccessToken();
      // Fetch full UserPublic after getting the new token
      const user = await getCurrentUser(tokenResponse.access_token);
      logDebug('store:tryRefresh:success', { user: user?.phone_or_username ?? null });
      set({
        accessToken: tokenResponse.access_token,
        user,
        isLoading: false,
      });
    } catch (err: unknown) {
      logDebug('store:tryRefresh:fail', { error: err instanceof Error ? err.message : String(err) });
      // Refresh cookie missing, expired, or server error — user must log in again.
      set({ accessToken: null, user: null, isLoading: false });
    }
  },

  logout: async () => {
    set({ isLoading: true });
    const { accessToken } = get();
    try {
      if (accessToken) {
        await apiLogout(accessToken);
      }
    } catch {
      // Best-effort — always clear local state even if the server request fails.
    } finally {
      set({ accessToken: null, user: null, isLoading: false });
    }
  },
}));
