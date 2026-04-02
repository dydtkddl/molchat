'use client';

import { useCallback, useEffect, useRef } from 'react';
import { MolChatWebSocket, WSEvent } from '@/lib/websocket';
import { useChatStore } from '@/stores/chatStore';

export function useChat(sessionId?: string) {
  const wsRef = useRef<MolChatWebSocket | null>(null);
  const {
    currentSessionId,
    addMessage,
    setStreaming,
    appendStreamToken,
    finalizeStream,
  } = useChatStore();

  const activeSession = sessionId || currentSessionId;

  useEffect(() => {
    if (!activeSession) return;

    const ws = new MolChatWebSocket(activeSession);
    wsRef.current = ws;

    ws.on('token', (event: WSEvent) => {
      appendStreamToken(event.data);
    });

    ws.on('tool_start', (event: WSEvent) => {
      // Could dispatch to a tool-call UI state
    });

    ws.on('done', (_event: WSEvent) => {
      finalizeStream();
    });

    ws.on('error', (event: WSEvent) => {
      finalizeStream();
      addMessage({
        id: `err-${Date.now()}`,
        role: 'assistant',
        content: `오류가 발생했습니다: ${event.data}`,
        timestamp: new Date().toISOString(),
      });
    });

    ws.connect();

    return () => {
      ws.disconnect();
      wsRef.current = null;
    };
  }, [activeSession]);

  const sendViaWs = useCallback(
    (content: string) => {
      if (!wsRef.current?.isConnected) return false;
      setStreaming(true);
      wsRef.current.send(content);
      return true;
    },
    []
  );

  return { sendViaWs, isConnected: wsRef.current?.isConnected ?? false };
}