export interface Source {
  id: number;
  chunk_id: string;
  table_name: string;
  entity_id: string;
  entity_name: string;
  source_url: string;
  text: string;
  /** Toàn văn nguồn dịch sang tiếng Việt; backend cũ có thể chưa có. */
  text_vi?: string;
}

/** Một dòng bảng chỉ số, backend đọc thẳng từ database. */
export interface StatRow {
  entity: string;
  table: string;
  level: string;
  infusion: string;
  attributes: Record<string, string>;
  source_url: string;
}

/** Ảnh đã duyệt gắn với các nguồn được backend xác minh. */
export interface AnswerImage {
  image_id: string;
  entity_name: string;
  media_url: string;
  caption: string;
  kind: 'entity';
  source_ids: number[];
  source_page_url: string;
  credit: string;
  width: number;
  height: number;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
  insufficient_evidence: boolean;
  needs_clarification: boolean;
  /** Agent đã trả lời nhưng không trích dẫn nào khớp bằng chứng; backend cũ không có trường này. */
  unverified?: boolean;
  clarification_options: { name: string; table_name: string }[];
  /** agentic: tối đa 3 lượt/lần chạy; thiếu bằng chứng được bắt đầu lại một lần, tổng tối đa 6 lượt. */
  mode: 'structured' | 'hybrid' | 'semantic' | 'agentic';
  warnings: string[];
  stats: StatRow[];
  images: AnswerImage[];
  /** Khách: lượt hỏi còn hôm nay; tài khoản hoặc không giới hạn: null/vắng. */
  guest_remaining?: number | null;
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
