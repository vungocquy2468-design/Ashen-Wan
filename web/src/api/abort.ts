/**
 * Tín hiệu hủy sau `ms` mili giây, hoặc sớm hơn nếu `outer` bị hủy.
 * Không dùng AbortSignal.any/timeout vì Safari trên iPhone đời cũ (iOS < 17.4 / < 16) chưa có,
 * làm mọi câu hỏi lỗi "AbortSignal.any is not a function".
 */
export function timeoutSignal(ms: number, outer?: AbortSignal | null): { signal: AbortSignal; clear: () => void } {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException('Hết thời gian chờ.', 'TimeoutError')), ms);
  const forward = () => controller.abort(outer?.reason);
  if (outer?.aborted) forward();
  else outer?.addEventListener('abort', forward, { once: true });
  return {
    signal: controller.signal,
    clear: () => { clearTimeout(timer); outer?.removeEventListener('abort', forward); },
  };
}
