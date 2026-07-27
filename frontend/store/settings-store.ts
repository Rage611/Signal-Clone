'use client';

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface SettingsState {
  readReceipts: boolean;
  enableToasts: boolean;
  enableSounds: boolean;
  setReadReceipts: (val: boolean) => void;
  setEnableToasts: (val: boolean) => void;
  setEnableSounds: (val: boolean) => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      readReceipts: true,
      enableToasts: true,
      enableSounds: true,
      setReadReceipts: (val) => set({ readReceipts: val }),
      setEnableToasts: (val) => set({ enableToasts: val }),
      setEnableSounds: (val) => set({ enableSounds: val }),
    }),
    {
      name: 'signal-settings-storage',
    }
  )
);
