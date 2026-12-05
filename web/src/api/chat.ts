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
  return { ...data, stats: data.stats ?? [], images: data.images ?? [] };
}

const isText = (value: unknown) => typeof value === 'string';

/** stats có thể vắng (backend cũ); nếu có thì mọi giá trị phải là chuỗi. */
function isStats(value: unknown): boolean {
  return value === undefined || Array.isArray(value) && value.every((row) => row && typeof row === 'object'
    && ['entity', 'table', 'level', 'infusion', 'source_url'].every((key) => isText(row[key]))
    && row.attributes && typeof row.attributes === 'object' && Object.values(row.attributes).every(isText));
}

/** Chỉ nhận đường dẫn media local và ảnh tham chiếu nguồn của chính câu trả lời. */
function isImages(data: Record<string, unknown>): boolean {
  if (data.images === undefined) return true;
  if (!Array.isArray(data.images) || data.images.length > 10) return false;
  if (data.images.length && (data.insufficient_evidence || data.needs_clarification || data.unverified)) return false;
  const sources = data.sources as ChatResponse['sources']; // Đã kiểm trước khi gọi isImages.
  const sourceIds = sources.map((source) => source.id);
  if (data.images.length && new Set(sourceIds).size !== sourceIds.length) return false;
  const seen = new Set<string>();
  const text = (value: unknown, max: number): value is string => typeof value === 'string'
    && value.trim().length > 0 && value.length <= max;
  const dimension = (value: unknown): value is number => typeof value === 'number'
    && Number.isInteger(value) && value > 0 && value <= 8192;
  return data.images.every((image: unknown) => {
    if (!image || typeof image !== 'object') return false;
    const row = image as Record<string, unknown>;
    if (typeof row.image_id !== 'string' || !/^[0-9a-f]{64}$/.test(row.image_id) || seen.has(row.image_id)) return false;
    seen.add(row.image_id);
    if (row.media_url !== `/api/media/${row.image_id}` || row.kind !== 'entity'
      || !text(row.entity_name, 300) || !text(row.caption, 300) || !text(row.credit, 2000)
      || !text(row.source_page_url, 2048) || !/^https:\/\/darksouls3\.wikidot\.com(?::443)?\/[^\s]+$/.test(row.source_page_url)
      || !dimension(row.width) || !dimension(row.height) || row.width * row.height > 25_000_000
      || !Array.isArray(row.source_ids) || !row.source_ids.length || row.source_ids.length > 10) return false;
    const ids = row.source_ids;
    return ids.every((id) => Number.isInteger(id) && id > 0) && new Set(ids).size === ids.length
      && JSON.stringify(ids) === JSON.stringify(sourceIds.filter((id) => ids.includes(id)));
  });
}

function isChatResponse(value: unknown): value is Omit<ChatResponse, 'stats' | 'images'>
  & { stats?: ChatResponse['stats']; images?: ChatResponse['images'] } {
  if (!value || typeof value !== 'object') return false;
  const data = value as Record<string, unknown>;
  return typeof data.answer === 'string' && typeof data.insufficient_evidence === 'boolean'
    && typeof data.needs_clarification === 'boolean'
    && (data.unverified === undefined || typeof data.unverified === 'boolean')
    && (data.guest_remaining == null || Number.isInteger(data.guest_remaining) && Number(data.guest_remaining) >= 0)
    && ['structured', 'hybrid', 'semantic', 'agentic'].includes(String(data.mode)) && isStats(data.stats)
    && Array.isArray(data.warnings) && data.warnings.every((item) => typeof item === 'string')
    && Array.isArray(data.clarification_options) && data.clarification_options.every((item) =>
      item && typeof item.name === 'string' && typeof item.table_name === 'string')
    && Array.isArray(data.sources) && data.sources.every((item) => item && Number.isInteger(item.id) && item.id > 0
      && (item.text_vi === undefined || isText(item.text_vi))
      && ['chunk_id', 'table_name', 'entity_id', 'entity_name', 'source_url', 'text']
        .every((key) => typeof item[key] === 'string')) && isImages(data);
}
