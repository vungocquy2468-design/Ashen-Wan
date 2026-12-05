import { useEffect, useLayoutEffect, useRef } from 'react';

interface Props {
  value: string;
  busy: boolean;
  disabled?: boolean;
  onChange: (value: string) => void;
  onSend: (value: string) => void;
  onStop: () => void;
}

export default function MessageInput({ value, busy, disabled, onChange, onSend, onStop }: Props) {
  const textarea = useRef<HTMLTextAreaElement>(null);
  function fitHeight() {
    const element = textarea.current;
    if (!element) return;
    element.style.height = 'auto';
    element.style.height = `${Math.min(160, Math.max(52, element.scrollHeight))}px`;
  }
  useLayoutEffect(fitHeight, [value]);
  // Đo lại khi bề rộng đổi: lúc mới gắn vào trang ô có thể chưa có bề rộng, chữ gợi ý bị tính
  // xuống dòng nhiều và chiều cao kẹt ở mức tối đa dù ô đang trống.
  useEffect(() => {
    const element = textarea.current;
    if (!element) return;
    let width = -1; // lần gọi đầu của ResizeObserver luôn đo lại
    const observer = new ResizeObserver(() => {
      if (element.clientWidth !== width) { width = element.clientWidth; fitHeight(); }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  // Nút dừng hiện ảnh phím Esc, nên phím Esc thật cũng dừng chờ (bỏ qua khi đang mở hộp thoại).
  useEffect(() => {
    if (!busy) return;
    function onKey(event: KeyboardEvent) {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      if (event.target instanceof Element && event.target.closest('dialog')) return;
      onStop();
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [busy, onStop]);

  function submit() {
    const question = value.trim();
    if (!busy && !disabled && question && question.length <= 4000) onSend(question);
  }

  return <div className="input-area">
    <form className="composer menu-frame" onSubmit={(event) => { event.preventDefault(); submit(); }}
      onClick={(event) => {
        if (event.target instanceof Element && !event.target.closest('textarea,button') && !window.getSelection()?.toString())
          textarea.current?.focus();
      }}>
      <span className="frame-backdrop" aria-hidden="true" />
      <label className="sr-only" htmlFor="question">Câu hỏi về Dark Souls III</label>
      <textarea id="question" ref={textarea} value={value} rows={1} maxLength={4000} disabled={busy || disabled}
        placeholder="Hỏi ASHEN WAN…" onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault(); submit();
          }
        }} />
      <div className="composer-bottom">
        <div className="composer-actions">
          {value.length > 3500 && <span className="character-count">{value.length}/4000</span>}
          {/* Ảnh phím thật: Enter để gửi, Esc để dừng chờ (phím Esc cũng dừng được, xem useEffect ở trên). */}
          {busy ? <button type="button" className="key-button" onClick={onStop} aria-label="Dừng chờ câu trả lời" title="Dừng chờ (Esc)">
            <img src="/ui/ds3/keys/key-esc.png" alt="" width="60" height="40" />
          </button> : <button type="submit" className="key-button" disabled={disabled || !value.trim()} aria-label="Gửi câu hỏi" title="Gửi (Enter)">
            <img src="/ui/ds3/keys/key-enter.png" alt="" width="60" height="40" />
          </button>}
        </div>
      </div>
    </form>
    <p className="ai-note">Ashen Wan có thể mắc sai sót. Hãy đối chiếu nguồn tham khảo.</p>
  </div>;
}
