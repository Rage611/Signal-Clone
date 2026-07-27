'use client';

import React, { useState, useEffect } from 'react';
import { X, Shield, ShieldCheck, UserMinus, UserPlus, Loader2, AlertCircle, Users, Check } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { useConversationDetail } from '@/hooks/useConversationDetail';
import { useContacts } from '@/hooks/useContacts';
import { useAuthStore } from '@/store/auth-store';
import { addParticipant, removeParticipant, updateParticipantRole } from '@/lib/api-client';

interface GroupInfoModalProps {
  conversationId: number;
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

export const GroupInfoModal: React.FC<GroupInfoModalProps> = ({
  conversationId,
  isOpen,
  onClose,
}) => {
  const queryClient = useQueryClient();
  const currentUser = useAuthStore((state) => state.user);
  const [isAddingMember, setIsAddingMember] = useState(false);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState('');

  const { data: detail, isLoading } = useConversationDetail(conversationId);
  const { data: contacts = [] } = useContacts();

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

  const isCurrentUserAdmin = detail?.participants.some(
    (p) => p.user_id === currentUser?.id && (p.role === 'ADMIN' || p.role === 'admin')
  );

  const existingMemberIds = new Set(detail?.participants.map((p) => p.user_id) || []);
  const availableContacts = contacts.filter((c) => !existingMemberIds.has(c.user.id));

  const refreshData = () => {
    queryClient.invalidateQueries({ queryKey: ['conversation', conversationId] });
    queryClient.invalidateQueries({ queryKey: ['conversations'] });
  };

  const handleAddMember = async (userId: number) => {
    setActionLoadingId(`add-${userId}`);
    setErrorMsg('');
    try {
      await addParticipant(conversationId, userId);
      refreshData();
      setIsAddingMember(false);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to add member');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleRemoveMember = async (userId: number, name: string) => {
    if (!window.confirm(`Remove ${name} from this group?`)) return;
    setActionLoadingId(`remove-${userId}`);
    setErrorMsg('');
    try {
      await removeParticipant(conversationId, userId);
      refreshData();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to remove member');
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleToggleRole = async (userId: number, currentRole: string, name: string) => {
    const newRole = currentRole.toLowerCase() === 'admin' ? 'member' : 'admin';
    const actionLabel = newRole === 'admin' ? 'promote' : 'demote';
    if (!window.confirm(`Are you sure you want to ${actionLabel} ${name}?`)) return;

    setActionLoadingId(`role-${userId}`);
    setErrorMsg('');
    try {
      await updateParticipantRole(conversationId, userId, newRole);
      refreshData();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : `Failed to ${actionLabel} member`);
    } finally {
      setActionLoadingId(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 select-none animate-in fade-in duration-200">
      <div
        onClick={(e) => e.stopPropagation()}
        className="bg-sidebar border border-border rounded-3xl w-full max-w-md max-h-[85vh] flex flex-col shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200"
      >
        {/* Header */}
        <div className="p-4 border-b border-border/60 flex items-center justify-between bg-main/50">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-full bg-accent/10 text-accent flex items-center justify-center font-bold text-sm">
              <Users className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-primary leading-tight">
                {detail?.name || 'Group Settings'}
              </h2>
              <p className="text-xs text-secondary">
                {detail?.participants.length || 0} members
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-500 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {isLoading ? (
            <div className="flex items-center justify-center py-12 text-secondary gap-2">
              <Loader2 className="w-5 h-5 animate-spin text-accent" />
              <span className="text-sm">Loading members...</span>
            </div>
          ) : (
            <>
              {/* Add Member Toggle for Admins */}
              {isCurrentUserAdmin && (
                <div className="bg-main/60 border border-border/50 rounded-2xl p-3">
                  {!isAddingMember ? (
                    <button
                      onClick={() => setIsAddingMember(true)}
                      className="w-full py-2 bg-accent/10 hover:bg-accent/20 text-accent rounded-xl text-xs font-bold transition-colors flex items-center justify-center gap-1.5 shadow-2xs cursor-pointer"
                    >
                      <UserPlus className="w-4 h-4" /> Add New Member
                    </button>
                  ) : (
                    <div className="space-y-2.5 animate-in fade-in duration-200">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-primary flex items-center gap-1">
                          <UserPlus className="w-3.5 h-3.5 text-accent" /> Select Contact to Add
                        </span>
                        <button
                          onClick={() => setIsAddingMember(false)}
                          className="text-[11px] text-secondary hover:text-primary"
                        >
                          Cancel
                        </button>
                      </div>

                      {availableContacts.length === 0 ? (
                        <p className="text-xs text-secondary text-center py-3">
                          No available contacts to add.
                        </p>
                      ) : (
                        <div className="max-h-40 overflow-y-auto space-y-1.5 pr-1">
                          {availableContacts.map((contact) => (
                            <div
                              key={contact.user.id}
                              className="flex items-center justify-between p-2 rounded-xl hover:bg-border/30 transition-colors"
                            >
                              <div className="flex items-center gap-2 min-w-0">
                                {contact.user.avatar_url ? (
                                  <img
                                    src={contact.user.avatar_url}
                                    alt={contact.user.display_name}
                                    className="w-7 h-7 rounded-full object-cover shrink-0"
                                  />
                                ) : (
                                  <div className="w-7 h-7 rounded-full bg-accent/20 text-accent font-semibold flex items-center justify-center text-[10px] shrink-0">
                                    {getInitials(contact.user.display_name)}
                                  </div>
                                )}
                                <span className="text-xs font-semibold text-primary truncate">
                                  {contact.user.display_name}
                                </span>
                              </div>
                              <button
                                onClick={() => handleAddMember(contact.user.id)}
                                disabled={actionLoadingId === `add-${contact.user.id}`}
                                className="px-2.5 py-1 bg-accent text-white rounded-lg text-[11px] font-semibold hover:bg-accent/90 transition-all flex items-center gap-1 shrink-0 shadow-2xs"
                              >
                                {actionLoadingId === `add-${contact.user.id}` ? (
                                  <Loader2 className="w-3 h-3 animate-spin" />
                                ) : (
                                  '+ Add'
                                )}
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* Members List */}
              <div className="space-y-2">
                <h3 className="text-xs font-bold text-secondary uppercase tracking-wider px-1">
                  Participants ({detail?.participants.length || 0})
                </h3>

                <div className="space-y-1 bg-main/40 border border-border/50 rounded-2xl p-2 divide-y divide-border/30">
                  {detail?.participants.map((member) => {
                    const isSelf = member.user_id === currentUser?.id;
                    const isAdmin = member.role.toLowerCase() === 'admin';

                    return (
                      <div
                        key={member.user_id}
                        className="py-2.5 px-2 flex items-center justify-between gap-2 first:pt-1 last:pb-1"
                      >
                        {/* Member Info */}
                        <div className="flex items-center gap-2.5 min-w-0">
                          <div className="relative shrink-0">
                            {member.avatar_url ? (
                              <img
                                src={member.avatar_url}
                                alt={member.display_name}
                                className="w-9 h-9 rounded-full object-cover border border-border/50"
                              />
                            ) : (
                              <div className="w-9 h-9 rounded-full bg-accent/80 text-white font-semibold flex items-center justify-center text-xs shadow-2xs">
                                {getInitials(member.display_name)}
                              </div>
                            )}
                            {member.is_online && (
                              <span
                                className="w-2.5 h-2.5 rounded-full bg-online-indicator absolute bottom-0 right-0 border-2 border-main"
                                title="Online"
                              />
                            )}
                          </div>

                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className="text-sm font-bold text-primary truncate">
                                {member.display_name} {isSelf && '(You)'}
                              </span>
                            </div>
                            <div className="flex items-center gap-1.5 mt-0.5">
                              <span
                                className={`inline-flex items-center gap-1 px-2 py-0.2 rounded-full text-[10px] font-bold uppercase tracking-wide ${
                                  isAdmin
                                    ? 'bg-accent/15 text-accent border border-accent/20'
                                    : 'bg-secondary/15 text-secondary border border-border/40'
                                }`}
                              >
                                {isAdmin ? <ShieldCheck className="w-3 h-3" /> : null}
                                {member.role}
                              </span>
                            </div>
                          </div>
                        </div>

                        {/* Admin Action Buttons (for other members) */}
                        {isCurrentUserAdmin && !isSelf && (
                          <div className="flex items-center gap-1 shrink-0">
                            {/* Toggle Admin Role Button */}
                            <button
                              onClick={() =>
                                handleToggleRole(member.user_id, member.role, member.display_name)
                              }
                              disabled={actionLoadingId === `role-${member.user_id}`}
                              title={isAdmin ? 'Demote to Member' : 'Promote to Admin'}
                              className={`p-2 rounded-xl transition-colors border ${
                                isAdmin
                                  ? 'bg-amber-500/10 text-amber-500 border-amber-500/20 hover:bg-amber-500/20'
                                  : 'bg-accent/10 text-accent border-accent/20 hover:bg-accent/20'
                              }`}
                            >
                              {actionLoadingId === `role-${member.user_id}` ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                              ) : isAdmin ? (
                                <Shield className="w-4 h-4" />
                              ) : (
                                <ShieldCheck className="w-4 h-4" />
                              )}
                            </button>

                            {/* Remove Member Button */}
                            <button
                              onClick={() => handleRemoveMember(member.user_id, member.display_name)}
                              disabled={actionLoadingId === `remove-${member.user_id}`}
                              title="Remove from group"
                              className="p-2 bg-red-500/10 text-red-500 border border-red-500/20 rounded-xl hover:bg-red-500/20 transition-colors"
                            >
                              {actionLoadingId === `remove-${member.user_id}` ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                              ) : (
                                <UserMinus className="w-4 h-4" />
                              )}
                            </button>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="p-3.5 border-t border-border/60 bg-main/50 flex justify-end">
          <button
            onClick={onClose}
            className="px-5 py-2 bg-sidebar border border-border hover:bg-border/40 rounded-xl text-xs font-bold text-primary transition-colors shadow-2xs"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
