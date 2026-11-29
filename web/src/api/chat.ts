import { apiRequest } from './client.ts';
import type { ChatResponse, HistoryTurn, Turn } from './types.ts';

/** Backend nhớ tối đa 2 lượt trước trong cùng phiên. */
export const MAX_HISTORY_TURNS = 2;

/** Tối đa 2 lượt đã có trả lời, đứng trước lượt `beforeId` nếu có (cũ trước, mới sau). */
export function chatHistory(turns: Turn[], beforeId?: string): HistoryTurn[] {
  const end = turns.findIndex((turn) => turn.id === beforeId);
  return (end < 0 ? turns : turns.slice(0, end))
    .flatMap((turn) => turn.response ? [{ question: turn.question, answer: turn.response.answer }] : [])
    .slice(-MAX_HISTORY_TURNS);
}

export async function askQuestion(query: string,
  { signal, history = [] }: { signal?: AbortSignal; history?: HistoryTurn[] } = {}): Promise<ChatResponse> {
  const data = await apiRequest('/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(history.length ? { query, history } : { query }), signal,
  });
  if (!isChatResponse(data)) throw new Error('Máy chủ trả dữ liệu không hợp lệ. Vui lòng thử lại.');
  return data;
}

function isChatResponse(value: unknown): value is ChatResponse {
  if (!value || typeof value !== 'object') return false;
  const data = value as Record<string, unknown>;
  return typeof data.answer === 'string' && typeof data.insufficient_evidence === 'boolean'
    && typeof data.needs_clarification === 'boolean'
    && ['structured', 'hybrid', 'semantic'].includes(String(data.mode))
    && Array.isArray(data.warnings) && data.warnings.every((item) => typeof item === 'string')
    && Array.isArray(data.clarification_options) && data.clarification_options.every((item) =>
      item && typeof item.name === 'string' && typeof item.table_name === 'string')
    && Array.isArray(data.sources) && data.sources.every((item) => item && Number.isInteger(item.id) && item.id > 0
      && ['chunk_id', 'table_name', 'entity_id', 'entity_name', 'source_url', 'text']
        .every((key) => typeof item[key] === 'string'));
}
