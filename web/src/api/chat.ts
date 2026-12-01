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
  return { ...data, stats: data.stats ?? [] };
}

const isText = (value: unknown) => typeof value === 'string';

/** stats có thể vắng (backend cũ); nếu có thì mọi giá trị phải là chuỗi. */
function isStats(value: unknown): boolean {
  return value === undefined || Array.isArray(value) && value.every((row) => row && typeof row === 'object'
    && ['entity', 'table', 'level', 'infusion', 'source_url'].every((key) => isText(row[key]))
    && row.attributes && typeof row.attributes === 'object' && Object.values(row.attributes).every(isText));
}

function isChatResponse(value: unknown): value is Omit<ChatResponse, 'stats'> & { stats?: ChatResponse['stats'] } {
  if (!value || typeof value !== 'object') return false;
  const data = value as Record<string, unknown>;
  return typeof data.answer === 'string' && typeof data.insufficient_evidence === 'boolean'
    && typeof data.needs_clarification === 'boolean'
    && (data.unverified === undefined || typeof data.unverified === 'boolean')
    && ['structured', 'hybrid', 'semantic', 'agentic'].includes(String(data.mode)) && isStats(data.stats)
    && Array.isArray(data.warnings) && data.warnings.every((item) => typeof item === 'string')
    && Array.isArray(data.clarification_options) && data.clarification_options.every((item) =>
      item && typeof item.name === 'string' && typeof item.table_name === 'string')
    && Array.isArray(data.sources) && data.sources.every((item) => item && Number.isInteger(item.id) && item.id > 0
      && (item.text_vi === undefined || isText(item.text_vi))
      && ['chunk_id', 'table_name', 'entity_id', 'entity_name', 'source_url', 'text']
        .every((key) => typeof item[key] === 'string'));
}
