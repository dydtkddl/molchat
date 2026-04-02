'use client';

import { useEffect, useState } from 'react';
import { Plus, MessageCircle, Trash2 } from 'lucide-react';
import clsx from 'clsx';
import { useChatStore } from '@/stores/chatStore';
import { apiClient } from '@/lib/api';
import type { Session } from '@/types/chat';

export default function Sidebar() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const { currentSessionId, setSession, resetChat } = useChatStore();

  useEffect(() => {
    apiClient
      .listSessions()
      .then((data) => setSessions(data.sessions || []))
      .catch(() => {});
  }, [currentSessionId]);

  const handleNewChat = () => {
    resetChat();
  };

  const handleSelect = (session: Session) => {
    setSession(session.id);
  };

  return (
    <aside className="flex h-full w-[280px] flex-col bg-surface-900/50">
      {/* New chat button */}
      <div className="p-3">
        <button
          onClick={handleNewChat}
          className="flex w-full items-center gap-2 rounded-xl border border-surface-800/60 bg-surface-800/30 px-4 py-2.5 text-sm font-medium text-surface-300 transition hover:border-brand-500/30 hover:bg-surface-800/60 hover:text-surface-100"
        >
          <Plus className="h-4 w-4" />
          새 대화
        </button>
      </div>

      {/* Session list */}
      <div className="flex-1 overflow-y-auto px-3 pb-3 scrollbar-hide">
        <p className="mb-2 px-2 text-2xs font-semibold uppercase tracking-wider text-surface-600">
          대화 목록
        </p>

        {sessions.length === 0 ? (
          <p className="px-2 text-xs text-surface-600">대화 기록이 없습니다</p>
        ) : (
          <div className="space-y-0.5">
            {sessions.map((session) => (
              <button
                key={session.id}
                onClick={() => handleSelect(session)}
                className={clsx(
                  'group flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition',
                  currentSessionId === session.id
                    ? 'bg-brand-500/10 text-brand-400'
                    : 'text-surface-400 hover:bg-surface-800/50 hover:text-surface-200'
                )}
              >
                <MessageCircle className="h-3.5 w-3.5 shrink-0" />
                <span className="flex-1 truncate">{session.title || 'Untitled'}</span>
                <span className="shrink-0 text-2xs text-surface-600">
                  {session.message_count}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="border-t border-surface-800/40 p-3">
        <p className="text-center text-2xs text-surface-600">MolChat v1.0.0</p>
      </div>
    </aside>
  );
}