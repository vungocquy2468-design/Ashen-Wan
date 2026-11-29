import { useEffect, useState } from 'react';
import type { Conversation } from '../api/types';
import { categories, icon } from '../ui/icons';

interface Props {
  open: boolean;
  busy: boolean;
  conversations: Conversation[];
  activeId: string;
  onNew: () => void;
  onSelect: (id: string) => void;
  onAbout: () => void;
  onAsk: (question: string) => void;
  onDelete: (id: string) => void;
}

export default function Sidebar({ open, busy, conversations, activeId, onNew, onSelect, onAbout, onAsk, onDelete }: Props) {
  const history = conversations.filter((item) => item.turns.length);
  const [openLabel, setOpenLabel] = useState<string | null>(null);
  // Đang chờ câu trả lời thì thu gọn danh sách câu hỏi mẫu (mọi câu đều bị khóa lúc đó, để mở chỉ chiếm chỗ).
  useEffect(() => { if (busy) setOpenLabel(null); }, [busy]);
  const openCategory = busy ? undefined : categories.find((item) => item.label === openLabel);
  return <aside id="conversation-sidebar" className="sidebar" hidden={!open} aria-label="Menu và lịch sử trò chuyện"
    aria-busy={busy || undefined}>
    <a className="brand" href="/" aria-label="Ashen Wan — trang chat">
      <span className="wordmark">ASHEN <strong>WAN</strong></span>
    </a>
    {/* Chỉ phần giữa cuộn; logo (thẳng hàng với nút Darksign cố định) và chân thanh bên đứng yên. */}
    <div className="sidebar-scroll">
    <nav className="main-nav" aria-label="Điều hướng chính">
      <button type="button" className="menu-row" onClick={onNew} disabled={busy}>
        <img className="menu-icon" src="/ui/ds3/icons/white-sign-soapstone.png" alt="" width="28" height="28" />Trò chuyện mới
      </button>
      <button type="button" className="menu-row" onClick={onAbout} disabled={busy}>
        <img className="menu-icon" src="/ui/ds3/icons/great-swamp-pyromancy-tome.png" alt="" width="28" height="28" />
        Về dự án
      </button>
    </nav>
    <section className="categories" aria-labelledby="categories-heading">
      <h2 id="categories-heading">Khám phá</h2>
      <div className="category-grid">{categories.map((item) => <button type="button" key={item.label}
        className={`category${item.label === openLabel ? ' selected' : ''}`} aria-expanded={item.label === openLabel}
        aria-controls="category-questions" disabled={busy} onClick={() => setOpenLabel(item.label === openLabel ? null : item.label)}
        title={`Câu hỏi mẫu về ${item.label.toLowerCase()}`}>
        <img src={icon(item.icon)} alt="" width="40" height="40" /><span>{item.label}</span>
      </button>)}</div>
      {openCategory && <ul className="category-questions" id="category-questions" aria-label={`Câu hỏi mẫu: ${openCategory.label}`}>
        {openCategory.questions.map((question) => <li key={question}>
          <button type="button" disabled={busy} onClick={() => onAsk(question)}>
            <span aria-hidden="true">›</span>{question}
          </button>
        </li>)}
      </ul>}
    </section>
    <section className="conversation-history" aria-labelledby={history.length ? 'history-heading' : undefined}>
      {history.length > 0 && <>
        <h2 id="history-heading">Trong phiên này</h2>
        <ul className="history-list">{history.map((item) => <li key={item.id}
          className={`history-item${item.id === activeId ? ' selected' : ''}`}>
          <button type="button" disabled={busy} title={item.title} aria-current={item.id === activeId ? 'true' : undefined}
            className="history-row" onClick={() => onSelect(item.id)}>
            <img className="history-icon" src={icon('young-white-branch')} alt="" width="28" height="28" />
            <span>{item.title}</span>
          </button>
          <button type="button" className="history-delete" disabled={busy} onClick={() => onDelete(item.id)}
            aria-label={`Xóa cuộc trò chuyện: ${item.title}`} title="Xóa cuộc trò chuyện">
            <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18" /></svg>
          </button>
        </li>)}</ul>
      </>}
    </section>
    </div>
    <footer className="sidebar-foot">
      <img src={icon('homeward-bone')} alt="" width="40" height="40" />
      <div><span>Người lữ hành</span><small>Chế độ khách</small></div>
    </footer>
  </aside>;
}
