import { useEffect, useRef, useState } from 'react';
import BrandWearFilter from '../components/BrandWearFilter';
import LoginBackdrop from '../components/LoginBackdrop';
import '../styles/login.css';

// Logo vẽ lại bằng SVG một màu (currentColor = trắng ngà) cho đồng bộ với chữ và nền tối, không dùng màu hãng.
const providers = [
  { id: 'google', label: 'Google', logo: <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M12.48 10.92v3.28h7.84c-.24 1.84-.85 3.19-1.79 4.13-1.15 1.15-2.93 2.4-6.05 2.4-4.83 0-8.6-3.89-8.6-8.72s3.77-8.72 8.6-8.72c2.6 0 4.51 1.03 5.91 2.35l2.31-2.31C18.75 1.44 16.13 0 12.48 0 5.87 0 .31 5.39.31 12s5.56 12 12.17 12c3.57 0 6.27-1.17 8.37-3.36 2.16-2.16 2.84-5.21 2.84-7.67 0-.76-.05-1.47-.17-2.05H12.48z" />
  </svg> },
  { id: 'discord', label: 'Discord', logo: <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M20.32 4.37A19.8 19.8 0 0 0 15.4 2.85a.07.07 0 0 0-.08.04c-.21.38-.45.87-.61 1.25a18.27 18.27 0 0 0-5.49 0 12.6 12.6 0 0 0-.62-1.25.08.08 0 0 0-.08-.04 19.74 19.74 0 0 0-4.88 1.52.07.07 0 0 0-.03.03C.53 9.05-.32 13.58.1 18.06a.08.08 0 0 0 .03.06 19.9 19.9 0 0 0 5.99 3.03.08.08 0 0 0 .08-.03c.46-.63.87-1.3 1.23-1.99a.08.08 0 0 0-.04-.11 13.1 13.1 0 0 1-1.87-.89.08.08 0 0 1-.01-.13l.37-.29a.07.07 0 0 1 .08-.01c3.93 1.79 8.18 1.79 12.06 0a.07.07 0 0 1 .08.01l.37.29a.08.08 0 0 1-.01.13c-.6.35-1.22.65-1.87.89a.08.08 0 0 0-.04.11c.36.7.78 1.36 1.23 1.99a.08.08 0 0 0 .08.03 19.84 19.84 0 0 0 6-3.03.08.08 0 0 0 .03-.06c.5-5.18-.84-9.67-3.55-13.66a.06.06 0 0 0-.03-.03zM8.02 15.33c-1.18 0-2.16-1.09-2.16-2.42s.96-2.42 2.16-2.42c1.21 0 2.18 1.1 2.16 2.42 0 1.33-.96 2.42-2.16 2.42zm7.97 0c-1.18 0-2.15-1.09-2.15-2.42s.95-2.42 2.15-2.42c1.21 0 2.18 1.1 2.16 2.42 0 1.33-.95 2.42-2.16 2.42z" />
  </svg> },
];

// Khách: ngọn lửa tự vẽ, cùng nét một màu với hai logo trên.
const guestLogo = <svg viewBox="0 0 24 24" aria-hidden="true">
  <path d="M12.6 1.5c.5 3.2-1 5-2.6 6.9C8.4 10.3 6.5 12.4 6.5 15.4a5.5 5.5 0 0 0 11 0c0-2.3-1-4.1-2.3-5.5.1 1.9-.6 3.2-1.9 3.8.7-4-.4-8.3-.7-12.2z" />
  <path d="M5 22.5h14" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
</svg>;

const POSTER = '/images/firelink-shrine.jpg';

interface Props {
  googleEnabled: boolean;
  discordEnabled: boolean;
  loading: boolean;
  error: string;
  onRetry?: () => void;
  // Có khi server bật GUEST_CHAT_ENABLED: máy vào bằng IP Wi-Fi/Radmin không đăng nhập Google/Discord được.
  onGuest?: () => void;
}

export default function LoginPage({ googleEnabled, discordEnabled, loading, error, onRetry, onGuest }: Props) {
  const video = useRef<HTMLVideoElement>(null);
  const [videoFailed, setVideoFailed] = useState(false);
  const [muted, setMuted] = useState(false);
  // true khi trình duyệt buộc tắt tiếng (chặn tự phát có tiếng), khác với người dùng tự tắt.
  const autoMuted = useRef(false);

  useEffect(() => {
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    // Mặc định có tiếng: thử phát có tiếng; trình duyệt chặn (chưa có thao tác) thì phát không tiếng,
    // rồi mở tiếng ở lần bấm, chạm hoặc gõ phím đầu tiên trên trang.
    function sync() {
      const element = video.current;
      if (!element) return;
      // Video chỉ làm nền: dừng khi tab bị ẩn hoặc người dùng chọn giảm chuyển động.
      if (motion.matches || document.hidden) { element.pause(); return; }
      element.play().catch(() => {
        if (element.muted) return;
        element.muted = true;
        autoMuted.current = true;
        setMuted(true);
        void element.play().catch(() => {});
      });
    }
    function stopListening() {
      document.removeEventListener('pointerdown', unmute);
      document.removeEventListener('keydown', unmute);
    }
    function unmute(event: Event) {
      const element = video.current;
      // Lần chạm đầu rơi vào nút tiếng thì để nút tự xử lý, không mở rồi tắt ngay.
      const onSoundButton = event.target instanceof Element && event.target.closest('.login-sound');
      if (element && autoMuted.current && !onSoundButton) {
        element.muted = false;
        setMuted(false);
      }
      autoMuted.current = false;
      stopListening();
    }
    sync();
    motion.addEventListener('change', sync);
    document.addEventListener('visibilitychange', sync);
    document.addEventListener('pointerdown', unmute);
    document.addEventListener('keydown', unmute);
    return () => {
      motion.removeEventListener('change', sync);
      document.removeEventListener('visibilitychange', sync);
      stopListening();
    };
  }, [videoFailed]);

  function toggleSound() {
    const element = video.current;
    if (!element) return;
    autoMuted.current = false;
    element.muted = !muted;
    setMuted(!muted);
  }

  return <main className="login-page" aria-labelledby="login-heading">
    {/* Nền cả trang: tranh Fire Keeper trao lửa đứng yên, chỉ đốm lửa và ánh sáng ở tay chuyển động. */}
    <LoginBackdrop />
    <BrandWearFilter />
    {/* Cùng logo với thanh bên màn chat: vòng Darksign + wordmark sờn. */}
    <header className="login-brand">
      <span className="login-mark"><img src="/darksign.png" alt="" width="512" height="512" /></span>
      <span className="wordmark">ASHEN <strong>WAN</strong></span>
    </header>
    <div className="login-layout">
      <section className="login-content">
        {/* Tiêu đề chỉ cho trình đọc màn hình: người dùng muốn bỏ chữ hiển thị, trang vẫn cần một h1. */}
        <h1 id="login-heading" className="sr-only">Vào Ashen Wan</h1>
        <div className="login-menu" role="group" aria-label="Cách vào Ashen Wan">
          {providers.map((provider) => <button key={provider.id} type="button" className="login-row menu-row"
            disabled={!(provider.id === 'google' ? googleEnabled : discordEnabled)}
            onClick={() => { window.location.assign(`/api/auth/${provider.id}/login`); }}
            aria-describedby="login-note">
            <span className="login-logo">{provider.logo}</span>
            <span>Đăng nhập bằng {provider.label}</span>
            <small>{(provider.id === 'google' ? googleEnabled : discordEnabled) ? '↗' : loading ? 'đang kiểm tra' : 'chưa mở'}</small>
          </button>)}
          {onGuest && <button type="button" className="login-row menu-row login-guest" onClick={onGuest}>
            <span className="login-logo">{guestLogo}</span>
            <span>Vào với tư cách khách</span>
            <small aria-hidden="true">↗</small>
          </button>}
        </div>
        <p id="login-note" className="login-note">Đăng nhập Google hoặc Discord không lưu email. Lịch sử trò chuyện hiện chỉ giữ trong bộ nhớ trang.</p>
        {error && <p className="login-note auth-error" role="alert">{error}</p>}
        {onRetry && <button type="button" className="menu-row" onClick={onRetry}>Kiểm tra lại kết nối</button>}
      </section>
      <figure className="login-visual">
        {videoFailed ? <img src={POSTER} alt="" /> : <>
          <video ref={video} poster={POSTER} loop playsInline preload="metadata" aria-hidden="true"
            disablePictureInPicture disableRemotePlayback>
            <source src="/videos/login.webm" type="video/webm" />
            {/* Lỗi ở nguồn cuối nghĩa là không nguồn nào dùng được: giữ ảnh tĩnh. */}
            <source src="/videos/login.mp4" type="video/mp4" onError={() => setVideoFailed(true)} />
            {/* Phụ đề lời Fire Keeper, chỉ tiếng Anh gốc theo yêu cầu; lời bài hát nền không đưa vào. */}
            <track kind="subtitles" src="/videos/login.en.vtt" srcLang="en" label="English" default />
          </video>
          <button type="button" className="login-sound" onClick={toggleSound}
            aria-label={muted ? 'Bật tiếng video' : 'Tắt tiếng video'} title={muted ? 'Bật tiếng' : 'Tắt tiếng'}>
            <svg aria-hidden="true" viewBox="0 0 24 24">
              <path d="M4 9h4l5-4v14l-5-4H4z" />
              {muted ? <path d="m16 9 5 6m0-6-5 6" /> : <path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12" />}
            </svg>
          </button>
        </>}
      </figure>
    </div>
  </main>;
}
