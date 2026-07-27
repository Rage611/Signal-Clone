'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { X, Search, UserPlus, Users, MessageSquare, Check, ShieldCheck, Loader2 } from 'lucide-react';
import { useContacts } from '@/hooks/useContacts';
import { useCreateConversation } from '@/hooks/useCreateConversation';
import { useAddContact } from '@/hooks/useAddContact';
import { useAuthStore } from '@/store/auth-store';
import { ApiError } from '@/lib/api-client';

interface NewConversationModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const getInitials = (name: string) => {
  if (!name || !name.trim()) return '?';
  const parts = name.trim().split(' ');
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
};

export const NewConversationModal: React.FC<NewConversationModalProps> = ({ isOpen, onClose }) => {
  const router = useRouter();
  const currentUser = useAuthStore((state) => state.user);

  const [activeTab, setActiveTab] = useState<'start_chat' | 'add_contact' | 'contacts'>('start_chat');
  const [searchQuery, setSearchQuery] = useState('');
  const [isGroupMode, setIsGroupMode] = useState(false);
  const [groupName, setGroupName] = useState('');
  const [selectedContactIds, setSelectedContactIds] = useState<number[]>([]);

  // Add Contact Form State
  const [phoneOrUsername, setPhoneOrUsername] = useState('');
  const [addSuccessMsg, setAddSuccessMsg] = useState('');
  const [addErrorMsg, setAddErrorMsg] = useState('');

  // Queries & Mutations
  const { data: contacts = [], isLoading: isContactsLoading } = useContacts(
    activeTab === 'start_chat' ? searchQuery : undefined
  );
  const { mutateAsync: createConv, isPending: isCreating } = useCreateConversation();
  const { mutateAsync: addContactMutate, isPending: isAdding } = useAddContact();

  if (!isOpen) return null;

  // Ensure current logged-in user is never shown in contacts list
  const validContacts = contacts.filter((c) => c.user.id !== currentUser?.id);

  const handleToggleContactSelect = (userId: number) => {
    setSelectedContactIds((prev) =>
      prev.includes(userId) ? prev.filter((id) => id !== userId) : [...prev, userId]
    );
  };

  const handleStartDirectChat = async (userId: number) => {
    try {
      const res = await createConv({
        type: 'direct',
        participant_user_ids: [userId],
      });
      onClose();
      router.push(`/conversations/${res.id}`);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Failed to start conversation');
    }
  };

  const handleCreateGroupChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!groupName.trim() || selectedContactIds.length === 0) return;
    try {
      const res = await createConv({
        type: 'group',
        name: groupName.trim(),
        participant_user_ids: selectedContactIds,
      });
      onClose();
      router.push(`/conversations/${res.id}`);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Failed to create group conversation');
    }
  };

  const handleAddContactSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAddSuccessMsg('');
    setAddErrorMsg('');
    if (!phoneOrUsername.trim()) return;

    try {
      await addContactMutate(phoneOrUsername.trim());
      setAddSuccessMsg(`Successfully added "${phoneOrUsername.trim()}" to contacts!`);
      setPhoneOrUsername('');
      setTimeout(() => {
        setAddSuccessMsg('');
        setActiveTab('start_chat');
      }, 1500);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setAddErrorMsg(err.detail);
      } else {
        setAddErrorMsg(err instanceof Error ? err.message : 'Failed to add contact');
      }
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 select-none animate-fadeIn">
      <div className="bg-sidebar border border-border rounded-2xl w-full max-w-md shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="p-4 border-b border-border/60 flex items-center justify-between bg-main/50">
          <h2 className="text-base font-bold text-primary flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-accent" />
            New Conversation
          </h2>
          <button
            onClick={onClose}
            className="p-1.5 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation Tabs */}
        <div className="flex border-b border-border/60 bg-main/20 text-xs font-semibold">
          <button
            onClick={() => {
              setActiveTab('start_chat');
              setAddSuccessMsg('');
              setAddErrorMsg('');
            }}
            className={`flex-1 py-3 border-b-2 transition-all flex items-center justify-center gap-1.5 ${
              activeTab === 'start_chat'
                ? 'border-accent text-accent bg-accent/5 dark:bg-accent/10'
                : 'border-transparent text-secondary hover:text-primary'
            }`}
          >
            <MessageSquare className="w-3.5 h-3.5" />
            Start Chat
          </button>
          <button
            onClick={() => {
              setActiveTab('add_contact');
              setAddSuccessMsg('');
              setAddErrorMsg('');
            }}
            className={`flex-1 py-3 border-b-2 transition-all flex items-center justify-center gap-1.5 ${
              activeTab === 'add_contact'
                ? 'border-accent text-accent bg-accent/5 dark:bg-accent/10'
                : 'border-transparent text-secondary hover:text-primary'
            }`}
          >
            <UserPlus className="w-3.5 h-3.5" />
            Add Contact
          </button>
          <button
            onClick={() => {
              setActiveTab('contacts');
              setAddSuccessMsg('');
              setAddErrorMsg('');
            }}
            className={`flex-1 py-3 border-b-2 transition-all flex items-center justify-center gap-1.5 ${
              activeTab === 'contacts'
                ? 'border-accent text-accent bg-accent/5 dark:bg-accent/10'
                : 'border-transparent text-secondary hover:text-primary'
            }`}
          >
            <Users className="w-3.5 h-3.5" />
            Contacts ({validContacts.length})
          </button>
        </div>

        {/* Tab 1: Start Chat */}
        {activeTab === 'start_chat' && (
          <div className="flex-1 flex flex-col overflow-hidden p-4 space-y-3">
            {/* Mode Toggle: Direct vs Group */}
            <div className="flex items-center justify-between bg-main p-2 rounded-xl border border-border/50">
              <span className="text-xs font-medium text-secondary pl-1 flex items-center gap-1.5">
                <Users className="w-4 h-4 text-accent" />
                Create Group Chat
              </span>
              <button
                type="button"
                onClick={() => {
                  setIsGroupMode(!isGroupMode);
                  setSelectedContactIds([]);
                  setGroupName('');
                }}
                className={`w-11 h-6 flex items-center rounded-full p-1 transition-colors ${
                  isGroupMode ? 'bg-accent' : 'bg-border'
                }`}
              >
                <div
                  className={`bg-white w-4 h-4 rounded-full shadow-md transform transition-transform ${
                    isGroupMode ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            {/* Group Name Input (Only in Group Mode) */}
            {isGroupMode && (
              <div className="space-y-1 animate-fadeIn">
                <input
                  type="text"
                  value={groupName}
                  onChange={(e) => setGroupName(e.target.value)}
                  placeholder="Group Name (required)"
                  className="w-full bg-main border border-border rounded-xl px-3 py-2 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
                />
              </div>
            )}

            {/* Search Bar */}
            <div className="relative flex items-center">
              <Search className="w-4 h-4 absolute left-3 text-secondary pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search contacts..."
                className="w-full bg-main border border-border/60 rounded-xl pl-9 pr-3 py-2 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
              />
            </div>

            {/* Contacts List */}
            <div className="flex-1 overflow-y-auto space-y-1 pr-1 max-h-[300px]">
              {isContactsLoading ? (
                <div className="flex items-center justify-center p-8 text-secondary gap-2 text-sm">
                  <Loader2 className="w-4 h-4 animate-spin" /> Loading contacts...
                </div>
              ) : validContacts.length === 0 ? (
                <div className="p-8 text-center text-secondary text-sm space-y-2">
                  <p>No contacts found.</p>
                  <button
                    onClick={() => setActiveTab('add_contact')}
                    className="text-accent hover:underline font-medium text-xs"
                  >
                    + Add a new contact
                  </button>
                </div>
              ) : (
                validContacts.map((contact) => {
                  const isSelected = selectedContactIds.includes(contact.user.id);
                  return (
                    <div
                      key={contact.id}
                      onClick={() => {
                        if (isGroupMode) {
                          handleToggleContactSelect(contact.user.id);
                        } else {
                          handleStartDirectChat(contact.user.id);
                        }
                      }}
                      className={`flex items-center justify-between p-2.5 rounded-xl cursor-pointer transition-colors ${
                        isSelected
                          ? 'bg-accent/15 dark:bg-accent/20 border border-accent/30'
                          : 'hover:bg-border/40 dark:hover:bg-border/20 border border-transparent'
                      }`}
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <div className="relative shrink-0">
                          {contact.user.avatar_url ? (
                            <img
                              src={contact.user.avatar_url}
                              alt={contact.user.display_name}
                              className="w-9 h-9 rounded-full object-cover border border-border/50"
                            />
                          ) : (
                            <div className="w-9 h-9 rounded-full bg-accent text-white font-semibold flex items-center justify-center text-xs shadow-xs">
                              {getInitials(contact.user.display_name)}
                            </div>
                          )}
                          {contact.user.is_online && (
                            <span className="absolute bottom-0 right-0 w-2.5 h-2.5 bg-online-indicator rounded-full border-2 border-sidebar" />
                          )}
                        </div>
                        <div className="min-w-0">
                          <h4 className="text-sm font-semibold text-primary truncate leading-tight">
                            {contact.user.display_name}
                          </h4>
                          <p className="text-[11px] text-secondary truncate">
                            @{contact.user.phone_or_username}
                          </p>
                        </div>
                      </div>

                      {isGroupMode && (
                        <div
                          className={`w-5 h-5 rounded-md border flex items-center justify-center transition-colors ${
                            isSelected
                              ? 'bg-accent border-accent text-white'
                              : 'border-border bg-main'
                          }`}
                        >
                          {isSelected && <Check className="w-3.5 h-3.5 stroke-[3]" />}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            {/* Group Submit Button */}
            {isGroupMode && (
              <form onSubmit={handleCreateGroupChat} className="pt-2 border-t border-border/60">
                <button
                  type="submit"
                  disabled={!groupName.trim() || selectedContactIds.length === 0 || isCreating}
                  className="w-full py-2.5 px-4 bg-accent hover:bg-accent/90 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm rounded-xl shadow-md transition-all flex items-center justify-center gap-2"
                >
                  {isCreating ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" /> Creating Group...
                    </>
                  ) : (
                    `Create Group (${selectedContactIds.length} selected)`
                  )}
                </button>
              </form>
            )}
          </div>
        )}

        {/* Tab 2: Add Contact */}
        {activeTab === 'add_contact' && (
          <form onSubmit={handleAddContactSubmit} className="p-5 space-y-4">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-secondary uppercase tracking-wider block">
                Username or Phone Number
              </label>
              <input
                type="text"
                value={phoneOrUsername}
                onChange={(e) => setPhoneOrUsername(e.target.value)}
                placeholder="e.g. bob or +123456789"
                className="w-full bg-main border border-border rounded-xl px-3.5 py-2.5 text-sm text-primary placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/50 transition-all"
                disabled={isAdding}
                autoFocus
              />
            </div>

            {addErrorMsg && (
              <div className="p-3 bg-red-500/10 border border-red-500/20 rounded-xl text-red-500 dark:text-red-400 text-xs font-medium animate-shake">
                {addErrorMsg}
              </div>
            )}

            {addSuccessMsg && (
              <div className="p-3 bg-green-500/10 border border-green-500/20 rounded-xl text-green-600 dark:text-green-400 text-xs font-medium flex items-center gap-2 animate-fadeIn">
                <ShieldCheck className="w-4 h-4 shrink-0" />
                {addSuccessMsg}
              </div>
            )}

            <button
              type="submit"
              disabled={!phoneOrUsername.trim() || isAdding}
              className="w-full py-2.5 px-4 bg-accent hover:bg-accent/90 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm rounded-xl shadow-md transition-all flex items-center justify-center gap-2"
            >
              {isAdding ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Adding...
                </>
              ) : (
                <>
                  <UserPlus className="w-4 h-4" /> Add Contact
                </>
              )}
            </button>
          </form>
        )}

        {/* Tab 3: Contacts List View */}
        {activeTab === 'contacts' && (
          <div className="flex-1 flex flex-col overflow-y-auto p-4 space-y-1.5 max-h-[360px]">
            {isContactsLoading ? (
              <div className="flex items-center justify-center p-8 text-secondary gap-2 text-sm">
                <Loader2 className="w-4 h-4 animate-spin" /> Loading contacts...
              </div>
            ) : validContacts.length === 0 ? (
              <div className="p-8 text-center text-secondary text-sm space-y-2">
                <p>Your contacts list is empty.</p>
                <button
                  onClick={() => setActiveTab('add_contact')}
                  className="text-accent hover:underline font-medium text-xs"
                >
                  + Add your first contact
                </button>
              </div>
            ) : (
              validContacts.map((contact) => (
                <div
                  key={contact.id}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-main/50 border border-border/40"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="relative shrink-0">
                      {contact.user.avatar_url ? (
                        <img
                          src={contact.user.avatar_url}
                          alt={contact.user.display_name}
                          className="w-10 h-10 rounded-full object-cover border border-border/50"
                        />
                      ) : (
                        <div className="w-10 h-10 rounded-full bg-accent text-white font-semibold flex items-center justify-center text-sm shadow-xs">
                          {getInitials(contact.user.display_name)}
                        </div>
                      )}
                      {contact.user.is_online && (
                        <span
                          title="Online"
                          className="absolute bottom-0 right-0 w-2.5 h-2.5 bg-online-indicator rounded-full border-2 border-sidebar"
                        />
                      )}
                    </div>
                    <div className="min-w-0">
                      <h4 className="text-sm font-semibold text-primary truncate leading-tight">
                        {contact.user.display_name}
                      </h4>
                      <p className="text-[11px] text-secondary truncate">
                        @{contact.user.phone_or_username}
                      </p>
                    </div>
                  </div>

                  <div className="text-right shrink-0 ml-2">
                    <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-border/40 text-secondary">
                      {contact.user.is_online ? 'Online' : 'Offline'}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
};
