import { useEffect, useRef, useState } from 'react';
import BrandWearFilter from '../components/BrandWearFilter';
import Sidebar from '../components/Sidebar';
import MessageInput from '../components/MessageInput';
import MessageList from '../components/MessageList';
import { useChat } from '../hooks/useChat';
import { icon } from '../ui/icons';
import type { Account } from '../api/auth';

const suggestions = [
  { question: 'Fire Keeper giúp Ashen One như thế nào?', icon: 'fire-keeper-soul', tag: 'NPC' },
  { question: 'Estus Shard dùng để làm gì?', icon: 'estus-shard', tag: 'Vật phẩm' },
  { question: 'Claymore Heavy +10 có sát thương vật lý bao nhiêu?', icon: 'claymore', tag: 'Vũ khí' },
];

/** Màn hẹp: thanh bên thành menu trượt (khớp @media (max-width: 900px) trong index.css). */
const SMALL_SCREEN = '(max-width: 900px)';

interface Props {
  account: Account | null;
  onAccountAction: () => void;
  accountBusy: boolean;
  accountError: string;
  onAdmin?: () => void;
  onAccessChanged?: () => void;
}

export default function ChatPage({ account, onAccountAction, accountBusy, accountError, onAdmin, onAccessChanged }: Props) {
  const chat = useChat(onAccessChanged);
  // Khách (account null) chỉ tới được đây khi server bật chế độ khách.
  const blocked = account?.chat_blocked ?? false;
  const [draft, setDraft] = useState('');
  const [smallScreen, setSmallScreen] = useState(() => matchMedia(SMALL_SCREEN).matches);
  const [sidebarOpen, setSidebarOpen] = useState(() => !matchMedia(SMALL_SCREEN).matches);
  const toggle = useRef<HTMLButtonElement>(null);
  const about = useRef<HTMLDialogElement>(null);
  const empty = chat.conversation.turns.length === 0;
  // Lượt khách còn lại lấy từ câu trả lời gần nhất có số này.
  const guestRemaining = account ? null : [...chat.conversation.turns].reverse()
    .find((turn) => typeof turn.response?.guest_remaining === 'number')?.response?.guest_remaining ?? null;

  useEffect(() => {
    const media = matchMedia(SMALL_SCREEN);
    function resize() { setSmallScreen(media.matches); setSidebarOpen(!media.matches); }
    media.addEventListener('change', resize);
    return () => media.removeEventListener('change', resize);
  }, []);

  function closeSidebar() {
    if (!smallScreen) return;
    setSidebarOpen(false);
    requestAnimationFrame(() => toggle.current?.focus());
  }

  function send(value: string) { if (blocked) return; void chat.send(value); setDraft(''); }
  function newChat() { chat.newConversation(); setDraft(''); closeSidebar(); }

  const composer = <MessageInput value={draft} onChange={setDraft} busy={chat.busy} disabled={blocked} onSend={send} onStop={chat.stop} />;

  return <div className={`workspace${sidebarOpen ? '' : ' sidebar-collapsed'}`} onKeyDown={(event) => {
    if (event.target instanceof Element && event.target.closest('dialog')) return;
    if (event.key === 'Escape' && sidebarOpen) closeSidebar();
    if (event.key === 'Tab' && smallScreen && sidebarOpen) {
      const controls = [...event.currentTarget.querySelectorAll<HTMLElement>('.sidebar-toggle, .sidebar button:not(:disabled), .sidebar a[href], .sidebar summary:not([aria-disabled="true"])')]
        .filter((element) => element.getClientRects().length);
      if (event.shiftKey && document.activeElement === controls[0]) { event.preventDefault(); controls.at(-1)?.focus(); }
      else if (!event.shiftKey && document.activeElement === controls.at(-1)) { event.preventDefault(); controls[0]?.focus(); }
    }
  }}>
    <a className="skip-link" href="#main">Đến nội dung chat</a>
    {/* Đặt ở gốc trang để .wordmark vẫn dùng được filter khi thanh bên bị ẩn. */}
    <BrandWearFilter />
    <button ref={toggle} type="button" className="sidebar-toggle" aria-controls="conversation-sidebar"
      aria-expanded={sidebarOpen} aria-label={sidebarOpen ? 'Đóng thanh bên' : 'Mở thanh bên'}
      title={sidebarOpen ? 'Đóng thanh bên' : 'Mở thanh bên'} onClick={() => {
        setSidebarOpen(!sidebarOpen);
        if (smallScreen && !sidebarOpen) requestAnimationFrame(() =>
          document.querySelector<HTMLButtonElement>('.main-nav button:not(:disabled)')?.focus());
      }}>
      <img src="/darksign.png" alt="" width="34" height="34" />
      <svg aria-hidden="true" viewBox="0 0 24 24"><path d={sidebarOpen ? 'M16 6l-6 6 6 6M5 5v14' : 'm8 6 6 6-6 6M19 5v14'} /></svg>
    </button>
    {!sidebarOpen && <button type="button" className="rail-new" onClick={newChat} disabled={chat.busy}
      aria-label="Trò chuyện mới" title="Trò chuyện mới"><img src={icon('white-sign-soapstone')} alt="" width="28" height="28" /></button>}
    <div className="mobile-topbar" inert={smallScreen && sidebarOpen}>
      <span>ASHEN <strong>WAN</strong></span><button type="button" onClick={newChat} disabled={chat.busy} aria-label="Trò chuyện mới"><img src={icon('white-sign-soapstone')} alt="" width="28" height="28" /></button>
    </div>
    {sidebarOpen && smallScreen && <button className="sidebar-scrim" type="button" aria-label="Đóng menu điều hướng"
      tabIndex={-1} onClick={closeSidebar} />}
    <Sidebar open={sidebarOpen} busy={chat.busy} conversations={chat.conversations} activeId={chat.conversation.id}
      account={account} onAccountAction={onAccountAction} accountBusy={accountBusy} accountError={accountError}
      onAdmin={onAdmin} chatBlocked={blocked}
      onNew={newChat} onSelect={(id) => { chat.select(id); setDraft(''); closeSidebar(); }}
      onAbout={() => { closeSidebar(); about.current?.showModal(); }}
      onAsk={(question) => { send(question); closeSidebar(); }}
      onDelete={(id) => {
        if (id === chat.conversation.id) setDraft('');
        chat.remove(id);
        // Nút vừa bấm biến mất; trả focus về nút "Trò chuyện mới" để bàn phím không bị lạc.
        requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('.main-nav button')?.focus());
      }} />
    <main id="main" className={`chat-panel${empty ? ' chat-empty' : ''}`} inert={smallScreen && sidebarOpen}>
      <div className="chat-content">
        {blocked && <p className="chat-access-note" role="status">Quyền chat của tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên.</p>}
        {guestRemaining !== null && <p className="guest-quota-note" role="status">Chế độ khách: còn {guestRemaining} lượt hỏi hôm nay.</p>}
        {empty ? <section className="welcome">
          <h1 className="sr-only">Hỏi đáp Dark Souls III</h1>
          {composer}
          <div className="suggestions" role="group" aria-label="Câu hỏi gợi ý">
            {suggestions.map((item) => <button type="button" key={item.question} onClick={() => send(item.question)} disabled={chat.busy || blocked}>
              <img src={icon(item.icon)} alt="" width="44" height="44" />
              <span className="suggestion-text"><small>{item.tag}</small>{item.question}</span>
            </button>)}
          </div>
        </section> : <>
          <h1 className="sr-only">Hỏi đáp Dark Souls III</h1>
          <MessageList turns={chat.conversation.turns} busy={chat.busy || blocked} onRetry={(turn) => { if (!blocked) void chat.send(turn.question, turn.id); }}
            onClarify={(query) => { setDraft(query); document.getElementById('question')?.focus(); }} />
        </>}
      </div>
      {!empty && <div className="conversation-composer"><p className="independent-note">Ashen Wan nhớ 2 câu hỏi gần nhất trong cuộc trò chuyện này; đổi chủ đề thì nên nêu rõ tên.</p>{composer}</div>}
    </main>
    <dialog className="about-dialog menu-frame" ref={about} aria-labelledby="about-title" onClose={() => toggle.current?.focus()}>
      <h2 id="about-title">Về Ashen Wan</h2>
      <p>Kho hỏi đáp về Dark Souls III: nhân vật, vật phẩm, trang bị và thế giới Lothric. Câu trả lời được tổng hợp từ tư liệu đã nhập và kèm nguồn để bạn đối chiếu.</p>
      <p>Chat bằng tài khoản Google, Discord hoặc với tư cách khách (nếu được bật). Lịch sử chỉ nằm trong phiên đang mở và mất khi tải lại trang; chưa đồng bộ giữa các thiết bị.</p>
      <p>Ashen Wan bắt đầu từ nhu cầu học hỏi. Khi lên đời máy gaming, tôi được anh em trong kênh Discord nào đó có tên Homelander giới thiệu vài tựa game. Chơi hết game này đến game khác, tới Dark Souls III thì tôi đã mê lối chơi lẫn phong cảnh của game.</p>
      <p>Nền tảng cốt lõi là dự án Index-Beast của nhóm 4 Hollows: Ashen Wan là dự án em, lấy ý tưởng từ dự án anh (<a className="about-link" href="https://github.com/vungocquy2468-design/Index-Beast" target="_blank" rel="noopener noreferrer">github.com/vungocquy2468-design/Index-Beast</a>).</p>
      <p>Dự án cộng đồng, không phải sản phẩm chính thức của FromSoftware hoặc Bandai Namco.</p>
      <form method="dialog"><button type="submit">Trở lại ngọn lửa</button></form>
    </dialog>
  </div>;
}
