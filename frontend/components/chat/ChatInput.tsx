'use client';

import React, { useState, useRef } from 'react';
import { Paperclip, Smile, Send } from 'lucide-react';

interface ChatInputProps {
  onSendMessage?: (text: string) => void;
  onTypingChange?: (isTyping: boolean) => void;
}

export const ChatInput: React.FC<ChatInputProps> = ({ onSendMessage, onTypingChange }) => {
  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const typingTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value;
    setText(val);

    if (val.trim()) {
      onTypingChange?.(true);
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
      typingTimeoutRef.current = setTimeout(() => {
        onTypingChange?.(false);
      }, 3000);
    } else {
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
      onTypingChange?.(false);
    }

    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        120
      )}px`;
    }
  };

  const handleSend = () => {
    if (!text.trim()) return;
    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    onTypingChange?.(false);
    onSendMessage?.(text);
    setText('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };


  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <footer className="p-3 bg-main border-t border-border shrink-0">
      <div className="flex items-end gap-2 bg-sidebar border border-border/70 rounded-2xl p-2 focus-within:ring-2 focus-within:ring-accent/40 transition-all">
        {/* Attachment Stub */}
        <button
          type="button"
          title="Attach File (Coming Soon)"
          className="p-2 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors shrink-0"
        >
          <Paperclip className="w-5 h-5" />
        </button>

        {/* Auto-growing Textarea */}
        <textarea
          ref={textareaRef}
          value={text}
          onChange={handleTextChange}
          onKeyDown={handleKeyDown}
          placeholder="Signal message"
          rows={1}
          className="flex-1 bg-transparent text-sm text-primary placeholder:text-secondary focus:outline-none resize-none py-2 px-1 max-h-[120px] overflow-y-auto leading-relaxed"
        />

        {/* Emoji Stub */}
        <button
          type="button"
          title="Add Emoji (Coming Soon)"
          className="p-2 text-secondary hover:text-primary hover:bg-border/40 rounded-full transition-colors shrink-0"
        >
          <Smile className="w-5 h-5" />
        </button>

        {/* Send Button */}
        <button
          type="button"
          onClick={handleSend}
          disabled={!text.trim()}
          title="Send Message"
          className={`p-2.5 rounded-full transition-all shrink-0 ${
            text.trim()
              ? 'bg-accent text-white shadow-xs hover:bg-accent/90 cursor-pointer active:scale-95'
              : 'bg-border/60 text-secondary cursor-not-allowed opacity-50'
          }`}
        >
          <Send className="w-4 h-4" />
        </button>
      </div>
    </footer>
  );
};
