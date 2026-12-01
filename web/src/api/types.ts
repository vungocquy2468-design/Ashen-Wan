export interface Source {
  id: number;
  chunk_id: string;
  table_name: string;
  entity_id: string;
  entity_name: string;
  source_url: string;
  text: string;
}

/** Một dòng bảng chỉ số, backend đọc thẳng từ database (không qua Gemini). */
export interface StatRow {
  entity: string;
  table: string;
  level: string;
  infusion: string;
  attributes: Record<string, string>;
  source_url: string;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
  insufficient_evidence: boolean;
  needs_clarification: boolean;
  /** Agent đã trả lời nhưng không trích dẫn nào khớp bằng chứng; backend cũ không có trường này. */
  unverified?: boolean;
  clarification_options: { name: string; table_name: string }[];
  /** agentic: câu phức, backend đã tra thêm từng đối tượng/bước (vẫn 1 request Gemini). */
  mode: 'structured' | 'hybrid' | 'semantic' | 'agentic';
  warnings: string[];
  stats: StatRow[];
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
