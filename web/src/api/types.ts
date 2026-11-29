export interface Source {
  id: number;
  chunk_id: string;
  table_name: string;
  entity_id: string;
  entity_name: string;
  source_url: string;
  text: string;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
  insufficient_evidence: boolean;
  needs_clarification: boolean;
  clarification_options: { name: string; table_name: string }[];
  mode: 'structured' | 'hybrid' | 'semantic';
  warnings: string[];
}

/** Một lượt trước gửi kèm câu hỏi mới để backend hiểu "nó", "cái đó"... */
export interface HistoryTurn {
  question: string;
  answer: string;
}

export interface Turn {
  id: string;
  question: string;
  response?: ChatResponse;
  error?: string;
  pending: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  turns: Turn[];
}
