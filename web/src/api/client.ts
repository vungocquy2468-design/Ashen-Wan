import { timeoutSignal } from './abort.ts';

const API_BASE = (import.meta.env?.VITE_API_BASE_URL ?? '/api').replace(/\/$/, '');

export class ChatAccessError extends Error {}

export function safeSourceUrl(value: string): string | undefined {
  try {
    const url = new URL(value);
    return ['https:', 'http:'].includes(url.protocol) ? url.href : undefined;
  } catch { return undefined; }
}

/** Mã ngắn ngẫu nhiên cho mỗi trình duyệt, chỉ để log backend phân biệt khách; không chứa thông tin cá nhân. */
function visitorId(): string {
  const make = () => Array.from(crypto.getRandomValues(new Uint8Array(3)), (b) => b.toString(16).padStart(2, '0')).join(''); // taste-skill-ignore: mã hex, không phải đánh số
  try {
    const saved = localStorage.getItem('visitor-id');
    if (saved) return saved;
    const id = make();
    localStorage.setItem('visitor-id', id);
    return id;
  } catch { return make(); }  // Không có localStorage (chế độ riêng tư): mã mới mỗi lần tải trang.
}
const VISITOR_ID = visitorId();

const GUEST_LIMITS: Record<string, string> = {
  guest_rate_limit: 'Bạn hỏi nhanh quá. Vui lòng chờ một phút rồi thử lại.',
  guest_daily_limit: 'Hôm nay bạn đã dùng hết lượt hỏi của khách. Đăng nhập để hỏi tiếp, hoặc quay lại vào ngày mai.',
  guest_total_limit: 'Hôm nay khách đã dùng hết lượt hỏi chung của máy chủ. Đăng nhập để hỏi tiếp, hoặc quay lại vào ngày mai.',
};

export async function apiRequest(path: string, init: RequestInit = {}): Promise<unknown> {
  // 3 lượt × (120s + 30s dự phòng retry), còn thời gian tra cứu.
  const { signal, clear } = timeoutSignal(500_000, init.signal);
  try { return await send(path, init, signal); }
  finally { clear(); }
}

async function send(path: string, init: RequestInit, signal: AbortSignal): Promise<unknown> {
  const headers = new Headers(init.headers);
  headers.set('X-Visitor-Id', VISITOR_ID);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers, signal, credentials: 'same-origin', cache: 'no-store' });
  } catch (error) {
    if (signal.aborted) throw signal.reason;
    throw new Error('Không kết nối được máy chủ. Kiểm tra backend rồi thử lại.', { cause: error });
  }
  if (!response.ok) {
    if (path === '/chat' && (response.status === 401 || response.status === 403)) {
      throw new ChatAccessError(response.status === 401 ? 'Phiên đã hết hạn. Vui lòng đăng nhập lại.'
        : 'Quyền chat đã bị khóa. Vui lòng liên hệ quản trị viên.');
    }
    if (path === '/chat' && response.status === 429) {
      // Hạn mức khách: backend trả mã lý do trong detail; 429 khác (OpenAI) dùng thông báo chung.
      const reason = await response.json().then((body) => body?.detail, () => undefined);
      if (typeof reason === 'string' && reason in GUEST_LIMITS) throw new Error(GUEST_LIMITS[reason]);
    }
    const messages: Record<number, string> = {
      422: 'Câu hỏi chưa hợp lệ hoặc quá dài. Hãy viết ngắn gọn hơn.',
      429: 'Đã chạm hạn mức hỏi đáp. Vui lòng chờ rồi thử lại.',
      502: 'Máy chủ chưa tạo được câu trả lời hợp lệ. Bạn có thể thử lại.',
      503: 'Dịch vụ hỏi đáp đang không sẵn sàng. Kiểm tra backend rồi thử lại.',
      504: 'Máy chủ phản hồi quá lâu. Vui lòng thử lại sau.',
    };
    throw new Error(messages[response.status] ?? `Không gửi được câu hỏi (HTTP ${response.status}).`);
  }
  try { return await response.json(); }
  catch {
    if (signal.aborted) throw signal.reason;
    throw new Error('Máy chủ trả dữ liệu không hợp lệ. Vui lòng thử lại.');
  }
}
