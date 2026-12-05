import { useEffect, useRef, useState } from 'react';
import { askQuestion, chatHistory } from '../api/chat';
import type { Conversation, Turn } from '../api/types';
import { ChatAccessError } from '../api/client';

/** randomUUID chỉ có trên localhost/HTTPS; mở qua IP LAN/Radmin thì dùng getRandomValues (có ở mọi nơi). */
function newId(): string {
  return crypto.randomUUID?.()
    ?? Array.from(crypto.getRandomValues(new Uint32Array(4)), (part) => part.toString(16)).join('-');
}

function fresh(): Conversation {
  return { id: newId(), title: 'Trò chuyện mới', turns: [] };
}

export function useChat(onAccessChanged?: () => void) {
  const [conversations, setConversations] = useState<Conversation[]>(() => [fresh()]);
  const [activeId, setActiveId] = useState(conversations[0].id);
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  const conversation = conversations.find((item) => item.id === activeId)!;

  useEffect(() => () => { request.current?.abort(); request.current = null; }, []);

  function update(id: string, turnId: string, patch: Partial<Turn>) {
    setConversations((items) => items.map((item) => item.id === id
      ? { ...item, turns: item.turns.map((turn) => turn.id === turnId ? { ...turn, ...patch } : turn) } : item));
  }

  async function send(question: string, retryId?: string) {
    question = question.trim();
    if (request.current || !question || question.length > 4000) return;
    const controller = new AbortController();
    const id = activeId;
    const turnId = retryId ?? newId();
    // Lấy trước khi thêm lượt mới; thử lại thì chỉ tính các lượt đứng trước lượt đó.
    const history = chatHistory(conversation.turns, retryId);
    request.current = controller;
    setBusy(true);
    if (retryId) update(id, turnId, { pending: true, error: undefined });
    else setConversations((items) => items.map((item) => item.id === id ? {
      ...item, title: item.turns.length ? item.title : question,
      turns: [...item.turns, { id: turnId, question, pending: true }],
    } : item));
    try {
      const response = await askQuestion(question, { signal: controller.signal, history });
      if (request.current === controller) update(id, turnId, { response, pending: false });
    } catch (error) {
      if (error instanceof ChatAccessError && request.current === controller) onAccessChanged?.();
      const message = controller.signal.aborted ? 'Đã dừng chờ câu trả lời.'
        : error instanceof DOMException && error.name === 'TimeoutError' ? 'Chờ quá lâu. Bạn có thể thử lại sau.'
        : error instanceof Error ? error.message : 'Không gửi được câu hỏi. Vui lòng thử lại.';
      if (request.current === controller) update(id, turnId, { error: message, pending: false });
    } finally {
      if (request.current === controller) { request.current = null; setBusy(false); }
    }
  }

  function newConversation() {
    if (request.current) return;
    if (!conversation.turns.length) return;
    const next = fresh();
    setConversations((items) => [next, ...items]);
    setActiveId(next.id);
  }

  function select(id: string) { if (!request.current) setActiveId(id); }

  /** Xóa một cuộc trò chuyện; nếu đang mở nó thì chuyển về màn trò chuyện mới. */
  function remove(id: string) {
    if (request.current) return;
    let rest = conversations.filter((item) => item.id !== id);
    if (id === activeId) {
      let empty = rest.find((item) => !item.turns.length);
      if (!empty) { empty = fresh(); rest = [empty, ...rest]; }
      setActiveId(empty.id);
    }
    setConversations(rest);
  }

  return { conversations, conversation, busy, send, newConversation, select, remove,
    stop: () => request.current?.abort() };
}
