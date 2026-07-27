'use client';

import React, { useState, useEffect } from 'react';
import {
  X,
  User,
  Moon,
  Sun,
  Shield,
  Bell,
  Laptop,
  Check,
  Smartphone,
  QrCode,
  Lock,
  Volume2,
  MessageSquare,
  Eye,
  Keyboard,
} from 'lucide-react';
import { useAuthStore } from '@/store/auth-store';
import { useSettingsStore } from '@/store/settings-store';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  isDarkMode: boolean;
  onToggleDarkMode?: () => void;
}

type SettingsTab = 'profile' | 'appearance' | 'privacy' | 'notifications' | 'devices';

const getInitials = (name: string) => {
  if (!name || !name.trim()) return '?';
  const parts = name.trim().split(' ');
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
};

export const SettingsModal: React.FC<SettingsModalProps> = ({
  isOpen,
  onClose,
  isDarkMode,
  onToggleDarkMode,
}) => {
  const user = useAuthStore((state) => state.user);
  const {
    readReceipts,
    enableToasts,
    enableSounds,
    setReadReceipts,
    setEnableToasts,
    setEnableSounds,
  } = useSettingsStore();

  const [activeTab, setActiveTab] = useState<SettingsTab>('profile');

  // Escape key listener
  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const displayName = user?.display_name || 'Signal User';
  const phoneOrUsername = user?.phone_or_username || '@user';

  const navItems: { id: SettingsTab; label: string; icon: React.ReactNode }[] = [
    { id: 'profile', label: 'Profile', icon: <User className="w-4 h-4" /> },
    { id: 'appearance', label: 'Appearance', icon: isDarkMode ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" /> },
    { id: 'privacy', label: 'Privacy', icon: <Shield className="w-4 h-4" /> },
    { id: 'notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" /> },
    { id: 'devices', label: 'Linked Devices', icon: <Laptop className="w-4 h-4" /> },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 select-none animate-in fade-in duration-200">
      <div
        onClick={(e) => e.stopPropagation()}
        className="bg-sidebar border border-border rounded-3xl w-full max-w-2xl h-[75vh] max-h-[600px] flex shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200"
      >
        {/* Left Sidebar Navigation */}
        <div className="w-48 md:w-56 bg-main/50 border-r border-border/60 p-3 flex flex-col justify-between shrink-0">
          <div className="space-y-1">
            <div className="px-3 py-2 mb-2 flex items-center justify-between">
              <h2 className="text-base font-bold text-primary">Settings</h2>
            </div>

            <nav className="space-y-1">
              {navItems.map((item) => {
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => setActiveTab(item.id)}
                    className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
                      isActive
                        ? 'bg-accent text-white shadow-2xs'
                        : 'text-secondary hover:text-primary hover:bg-border/30'
                    }`}
                  >
                    <span className={isActive ? 'text-white' : 'text-secondary'}>
                      {item.icon}
                    </span>
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="p-2 bg-main/40 rounded-2xl border border-border/40 text-[11px] text-secondary space-y-1">
            <p className="font-semibold text-primary flex items-center gap-1">
              <Lock className="w-3 h-3 text-accent" /> Signal Clone v0.1
            </p>
            <p className="opacity-80 leading-normal">
              Privacy-focused real-time messaging
            </p>
          </div>
        </div>

        {/* Right Content Area */}
        <div className="flex-1 flex flex-col bg-sidebar overflow-hidden">
          {/* Header */}
          <div className="p-4 border-b border-border/60 flex items-center justify-between bg-main/30">
            <h3 className="text-sm font-bold text-primary capitalize flex items-center gap-2">
              {navItems.find((i) => i.id === activeTab)?.icon}
              {navItems.find((i) => i.id === activeTab)?.label}
            </h3>
            <button
              onClick={onClose}
              className="p-1.5 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Tab Panes */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {/* 1. Profile Tab */}
            {activeTab === 'profile' && (
              <div className="space-y-6 max-w-md">
                <div className="flex items-center gap-4 p-4 bg-main/60 border border-border/50 rounded-2xl shadow-2xs">
                  <div className="relative shrink-0">
                    {user?.avatar_url ? (
                      <img
                        src={user.avatar_url}
                        alt={displayName}
                        className="w-16 h-16 rounded-full object-cover border-2 border-accent/40 shadow-sm"
                      />
                    ) : (
                      <div className="w-16 h-16 rounded-full bg-accent text-white font-bold flex items-center justify-center text-xl shadow-md">
                        {getInitials(displayName)}
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <h4 className="text-base font-bold text-primary truncate">
                      {displayName}
                    </h4>
                    <p className="text-xs text-secondary font-mono truncate mt-0.5">
                      {phoneOrUsername}
                    </p>
                    <span className="inline-block mt-2 px-2 py-0.5 bg-online-indicator/15 text-online-indicator rounded-full text-[10px] font-bold uppercase tracking-wider">
                      Active Account
                    </span>
                  </div>
                </div>

                <div className="space-y-3">
                  <h5 className="text-xs font-bold text-secondary uppercase tracking-wider">
                    Account Details
                  </h5>
                  <div className="bg-main/40 border border-border/50 rounded-2xl p-4 space-y-3 text-xs">
                    <div className="flex justify-between py-1 border-b border-border/40">
                      <span className="text-secondary">User ID</span>
                      <span className="font-mono font-bold text-primary">#{user?.id || 1}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-border/40">
                      <span className="text-secondary">Security</span>
                      <span className="font-semibold text-accent flex items-center gap-1">
                        <Lock className="w-3 h-3" /> End-to-End Encrypted
                      </span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-secondary">Status</span>
                      <span className="text-online-indicator font-semibold">Online</span>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* 2. Appearance Tab */}
            {activeTab === 'appearance' && (
              <div className="space-y-6 max-w-md">
                <div>
                  <h4 className="text-xs font-bold text-secondary uppercase tracking-wider mb-3">
                    Color Theme
                  </h4>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      onClick={() => {
                        if (isDarkMode && onToggleDarkMode) onToggleDarkMode();
                      }}
                      className={`p-4 rounded-2xl border flex flex-col items-center gap-2 transition-all cursor-pointer ${
                        !isDarkMode
                          ? 'bg-accent/10 border-accent text-accent font-bold shadow-xs'
                          : 'bg-main/40 border-border/60 text-secondary hover:text-primary'
                      }`}
                    >
                      <Sun className="w-6 h-6" />
                      <span className="text-xs">Light Mode</span>
                    </button>

                    <button
                      onClick={() => {
                        if (!isDarkMode && onToggleDarkMode) onToggleDarkMode();
                      }}
                      className={`p-4 rounded-2xl border flex flex-col items-center gap-2 transition-all cursor-pointer ${
                        isDarkMode
                          ? 'bg-accent/10 border-accent text-accent font-bold shadow-xs'
                          : 'bg-main/40 border-border/60 text-secondary hover:text-primary'
                      }`}
                    >
                      <Moon className="w-6 h-6" />
                      <span className="text-xs">Dark Mode</span>
                    </button>
                  </div>
                </div>

                <div className="pt-2">
                  <h4 className="text-xs font-bold text-secondary uppercase tracking-wider mb-3 flex items-center gap-1.5">
                    <Keyboard className="w-3.5 h-3.5 text-accent" /> Global Shortcuts
                  </h4>
                  <div className="bg-main/40 border border-border/50 rounded-2xl p-3 space-y-2 text-xs">
                    <div className="flex items-center justify-between py-1">
                      <span className="text-secondary">Focus Search</span>
                      <kbd className="px-2 py-0.5 bg-sidebar border border-border rounded font-mono font-bold text-[11px] text-primary shadow-2xs">
                        Ctrl + K / ⌘ + K
                      </kbd>
                    </div>
                    <div className="flex items-center justify-between py-1">
                      <span className="text-secondary">Close Modals</span>
                      <kbd className="px-2 py-0.5 bg-sidebar border border-border rounded font-mono font-bold text-[11px] text-primary shadow-2xs">
                        Esc
                      </kbd>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* 3. Privacy Tab */}
            {activeTab === 'privacy' && (
              <div className="space-y-4 max-w-md">
                <div className="bg-main/40 border border-border/50 rounded-2xl p-4 flex items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <h5 className="text-xs font-bold text-primary flex items-center gap-1.5">
                      <Eye className="w-4 h-4 text-accent" /> Read Receipts
                    </h5>
                    <p className="text-[11px] text-secondary leading-normal">
                      When disabled, you won&apos;t send or receive read checkmarks in direct conversations.
                    </p>
                  </div>
                  <button
                    onClick={() => setReadReceipts(!readReceipts)}
                    className={`w-11 h-6 rounded-full transition-colors relative shrink-0 cursor-pointer ${
                      readReceipts ? 'bg-accent' : 'bg-border'
                    }`}
                  >
                    <span
                      className={`w-4 h-4 rounded-full bg-white absolute top-1 transition-transform ${
                        readReceipts ? 'left-6 shadow-sm' : 'left-1'
                      }`}
                    />
                  </button>
                </div>

                <div className="bg-main/30 border border-border/40 rounded-2xl p-4 opacity-75 space-y-2">
                  <h5 className="text-xs font-bold text-primary flex items-center gap-1.5">
                    <Lock className="w-4 h-4 text-secondary" /> Screen Lock (Coming Soon)
                  </h5>
                  <p className="text-[11px] text-secondary leading-normal">
                    Require PIN, Touch ID, or Face ID to unlock Signal after inactivity.
                  </p>
                </div>
              </div>
            )}

            {/* 4. Notifications Tab */}
            {activeTab === 'notifications' && (
              <div className="space-y-4 max-w-md">
                <div className="bg-main/40 border border-border/50 rounded-2xl p-4 flex items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <h5 className="text-xs font-bold text-primary flex items-center gap-1.5">
                      <MessageSquare className="w-4 h-4 text-accent" /> Floating Toast Banners
                    </h5>
                    <p className="text-[11px] text-secondary leading-normal">
                      Display sleek notifications in the corner when receiving messages in other chats or when unfocused.
                    </p>
                  </div>
                  <button
                    onClick={() => setEnableToasts(!enableToasts)}
                    className={`w-11 h-6 rounded-full transition-colors relative shrink-0 cursor-pointer ${
                      enableToasts ? 'bg-accent' : 'bg-border'
                    }`}
                  >
                    <span
                      className={`w-4 h-4 rounded-full bg-white absolute top-1 transition-transform ${
                        enableToasts ? 'left-6 shadow-sm' : 'left-1'
                      }`}
                    />
                  </button>
                </div>

                <div className="bg-main/40 border border-border/50 rounded-2xl p-4 flex items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <h5 className="text-xs font-bold text-primary flex items-center gap-1.5">
                      <Volume2 className="w-4 h-4 text-accent" /> Message Audio Alerts
                    </h5>
                    <p className="text-[11px] text-secondary leading-normal">
                      Play a subtle sound when a new message arrives.
                    </p>
                  </div>
                  <button
                    onClick={() => setEnableSounds(!enableSounds)}
                    className={`w-11 h-6 rounded-full transition-colors relative shrink-0 cursor-pointer ${
                      enableSounds ? 'bg-accent' : 'bg-border'
                    }`}
                  >
                    <span
                      className={`w-4 h-4 rounded-full bg-white absolute top-1 transition-transform ${
                        enableSounds ? 'left-6 shadow-sm' : 'left-1'
                      }`}
                    />
                  </button>
                </div>
              </div>
            )}

            {/* 5. Linked Devices Tab */}
            {activeTab === 'devices' && (
              <div className="flex flex-col items-center justify-center text-center py-6 space-y-4 max-w-md mx-auto">
                <div className="w-16 h-16 rounded-3xl bg-accent/10 text-accent flex items-center justify-center shadow-inner">
                  <QrCode className="w-8 h-8" />
                </div>
                <div className="space-y-1">
                  <h4 className="text-sm font-bold text-primary">
                    Link Signal Desktop or iPad
                  </h4>
                  <p className="text-xs text-secondary max-w-xs leading-relaxed">
                    Scan the QR code from your linked device to sync your encrypted messages across multiple platforms.
                  </p>
                </div>
                <div className="p-4 rounded-2xl bg-main/60 border border-dashed border-border flex items-center gap-3 text-left w-full">
                  <div className="w-10 h-10 rounded-full bg-sidebar flex items-center justify-center text-secondary shrink-0">
                    <Smartphone className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs font-bold text-primary">Multi-Device Sync</p>
                    <p className="text-[10px] text-secondary">Coming in Signal Clone v2.0</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
