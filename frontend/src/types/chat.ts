export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  timestamp: string;
  model_used?: string;
  token_count?: number;
  toolCalls?: ToolCall[];
  confidence?: number;
  hallucination_flags?: string[];
  moleculeCard?: import("@/types/moleculeCard").MoleculeCardData;
}

export interface ToolCall {
  name: string;
  success?: boolean;
  arguments?: Record<string, any>;
  resultPreview?: string;
  elapsed_ms?: number;
}

export interface ChatResponse {
  session_id: string;
  message: {
    id: string;
    session_id: string;
    role: string;
    content: string;
    token_count?: number;
    model_used?: string;
    tool_calls?: Record<string, any>;
    created_at: string;
  };
  molecules_referenced: Record<string, any>[];
  tool_results: {
    tool: string;
    success: boolean;
    result_preview: string;
    elapsed_ms: number;
  }[];
  confidence?: number;
  hallucination_flags: string[];
  moleculeCard?: import("@/types/moleculeCard").MoleculeCardData;
  elapsed_ms: number;
}

export interface Session {
  id: string;
  title: string | null;
  model_used: string | null;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface SessionListResponse {
  total: number;
  limit: number;
  offset: number;
  sessions: Session[];
}