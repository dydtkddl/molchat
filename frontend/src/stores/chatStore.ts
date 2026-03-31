import { create } from 'zustand';
import { apiClient, api } from '@/lib/api';
import type { MoleculeCardData } from '@/types/moleculeCard';
import type { ChatMessage } from '@/types/chat';

interface ChatState {
  messages: ChatMessage[];
  currentSessionId: string | null;
  isStreaming: boolean;
  streamingContent: string;

  sendMessage: (content: string) => Promise<void>;
  addMessage: (message: ChatMessage) => void;
  setSession: (sessionId: string) => void;
  resetChat: () => void;
  setStreaming: (streaming: boolean) => void;
  appendStreamToken: (token: string) => void;
  finalizeStream: () => void;
}

export const useChatStore = create<ChatState>((set, get) => ({
  messages: [],
  currentSessionId: null,
  isStreaming: false,
  streamingContent: '',

  sendMessage: async (content: string) => {
    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content,
      timestamp: new Date().toISOString(),
    };

    set((s) => ({
      messages: [...s.messages, userMessage],
      isStreaming: true,
      streamingContent: '',
    }));

    try {
      const response = await apiClient.sendMessage(content, get().currentSessionId || undefined);

      const assistantMessage: ChatMessage = {
        id: response.message?.id || `asst-${Date.now()}`,
        role: 'assistant',
        content: response.message?.content || '',
        timestamp: response.message?.created_at || new Date().toISOString(),
        toolCalls: response.tool_results?.map((tr: any) => ({
          name: tr.tool,
          success: tr.success,
          arguments: {},
          resultPreview: tr.result_preview,
        })),
        confidence: response.confidence,
      };

      // Add message first, then try to fetch molecule card
      set((s) => ({
        messages: [...s.messages, assistantMessage],
        currentSessionId: response.session_id || s.currentSessionId,
        isStreaming: false,
        streamingContent: '',
      }));

      // If molecules were referenced, fetch the card for the first one
      const molRefs = response.molecules_referenced || [];
      if (molRefs.length > 0) {
        const firstMol = molRefs[0];
        const cardQuery = firstMol.name || firstMol.familiar_name;
        const cardCid = firstMol.cid;
        if (cardQuery || cardCid) {
          try {
            const cardData = await api.getMoleculeCard({
              q: cardQuery,
              cid: cardCid ? Number(cardCid) : undefined,
            });
            // Update the assistant message with the card data
            set((s) => ({
              messages: s.messages.map((m) =>
                m.id === assistantMessage.id
                  ? { ...m, moleculeCard: cardData }
                  : m
              ),
            }));
          } catch (e) {
            console.warn('Failed to fetch molecule card:', e);
          }
        }
      }
    } catch (error: any) {
      set((s) => ({
        messages: [
          ...s.messages,
          {
            id: `err-${Date.now()}`,
            role: 'assistant',
            content: `죄송합니다. 오류가 발생했습니다: ${error.message}`,
            timestamp: new Date().toISOString(),
          },
        ],
        isStreaming: false,
        streamingContent: '',
      }));
    }
  },

  addMessage: (message) =>
    set((s) => ({ messages: [...s.messages, message] })),

  setSession: (sessionId) =>
    set({ currentSessionId: sessionId, messages: [] }),

  resetChat: () =>
    set({ messages: [], currentSessionId: null, streamingContent: '' }),

  setStreaming: (streaming) =>
    set({ isStreaming: streaming, streamingContent: '' }),

  appendStreamToken: (token) =>
    set((s) => ({ streamingContent: s.streamingContent + token })),

  finalizeStream: () =>
    set((s) => {
      if (!s.streamingContent) return { isStreaming: false };
      const msg: ChatMessage = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        content: s.streamingContent,
        timestamp: new Date().toISOString(),
      };
      return {
        messages: [...s.messages, msg],
        isStreaming: false,
        streamingContent: '',
      };
    }),
}));