import { useEffect, useRef } from 'react';

// Nền màn vào: tranh tĩnh "Fire Keeper's Blessing" + hiệu ứng vẽ bằng canvas.
// Vẽ trên trình duyệt thay vì video: chạy theo tần số màn hình (60 khung/giây trở lên), chuyển động
// tính thẳng từ thời gian nên đều và không giật; video cũ tách đốm lửa bằng mặt nạ màu nên đốm lóe/tắt đột ngột.

const IMAGE = '/images/login-bg.jpg';
const IMAGE_W = 1920;
const IMAGE_H = 1080;
// Toạ độ trên ảnh gốc 1920×1080.
const HAND = { x: 980, y: 615 };
const CANDLES = [
  { x: 118, y: 578 }, { x: 142, y: 598 }, { x: 116, y: 878 }, { x: 424, y: 1040 }, { x: 1040, y: 900 },
];

type Ember = { x: number; speed: number; drift: number; sway: number; phase: number; size: number; offset: number };
type Speck = { x: number; y: number; size: number; period: number; phase: number };

// Sinh số giả ngẫu nhiên cố định để bố cục giống nhau mỗi lần mở trang.
function random(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}

// Đốm lửa bay lên: chia đều theo chiều ngang (mỗi đốm một ô, lệch ngẫu nhiên trong ô) để phủ đều cả khung.
function makeEmbers(count: number): Ember[] {
  const next = random(7);
  return Array.from({ length: count }, (_, i) => ({
    x: (i + next()) / count,
    speed: 0.035 + next() * 0.035,   // phần chiều cao ảnh mỗi giây
    drift: (next() - 0.5) * 0.02,
    sway: 6 + next() * 14,
    phase: next() * Math.PI * 2,
    size: 1.2 + next() * 1.8,
    offset: next(),
  }));
}

// Đốm li ti đứng gần yên, cháy nhấp nháy chậm; rải đều theo lưới để không dồn cục.
function makeSpecks(columns: number, rows: number): Speck[] {
  const next = random(42);
  const specks: Speck[] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < columns; c++) {
      specks.push({ x: (c + next()) / columns, y: (r + next()) / rows, size: 0.6 + next() * 1.1,
        period: 2.5 + next() * 3, phase: next() * Math.PI * 2 });
    }
  }
  return specks;
}

// Ảnh quầng sáng vẽ sẵn một lần, mỗi khung chỉ drawImage (nhanh hơn tạo gradient cho từng đốm).
function glowSprite(color: string) {
  const sprite = document.createElement('canvas');
  sprite.width = sprite.height = 64;
  const context = sprite.getContext('2d')!;
  const gradient = context.createRadialGradient(32, 32, 0, 32, 32, 32);
  gradient.addColorStop(0, color);
  gradient.addColorStop(0.25, color.replace(/[\d.]+\)$/, '0.55)'));
  gradient.addColorStop(1, color.replace(/[\d.]+\)$/, '0)'));
  context.fillStyle = gradient;
  context.fillRect(0, 0, 64, 64);
  return sprite;
}

export default function LoginBackdrop() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext('2d');
    if (!element || !context) return;
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const embers = makeEmbers(56);
    const specks = makeSpecks(16, 9);
    const fire = glowSprite('rgba(255, 140, 50, 1)');
    const white = glowSprite('rgba(255, 246, 228, 1)');
    let frame = 0;
    // Khung hình cover giống object-fit: cover của ảnh nền (tâm ảnh trùng tâm màn hình).
    let scale = 1, left = 0, top = 0, width = 0, height = 0;

    function resize() {
      const ratio = Math.min(devicePixelRatio || 1, 2);
      width = innerWidth;
      height = innerHeight;
      element!.width = Math.round(width * ratio);
      element!.height = Math.round(height * ratio);
      context!.setTransform(ratio, 0, 0, ratio, 0, 0);
      scale = Math.max(width / IMAGE_W, height / IMAGE_H);
      left = (width - IMAGE_W * scale) / 2;
      top = (height - IMAGE_H * scale) / 2;
    }

    function dot(sprite: HTMLCanvasElement, x: number, y: number, radius: number, alpha: number) {
      if (alpha <= 0) return;
      context!.globalAlpha = Math.min(alpha, 1);
      context!.drawImage(sprite, x - radius, y - radius, radius * 2, radius * 2);
    }

    function draw(time: number) {
      const t = time / 1000;
      context!.clearRect(0, 0, width, height);
      context!.globalCompositeOperation = 'lighter';
      const imageWidth = IMAGE_W * scale, imageHeight = IMAGE_H * scale;

      // Đốm li ti: sáng tắt theo sin chậm, chu kỳ riêng từng đốm nên lấp lánh đều khắp khung.
      for (const speck of specks) {
        const glow = 0.5 + 0.5 * Math.sin(t * (Math.PI * 2) / speck.period + speck.phase);
        const x = left + speck.x * imageWidth + Math.sin(t * 0.3 + speck.phase) * 3 * scale;
        const y = top + speck.y * imageHeight + Math.cos(t * 0.25 + speck.phase) * 3 * scale;
        dot(fire, x, y, speck.size * 4 * scale + 1.5, glow * glow * 0.8);
      }

      // Tàn lửa bay từ đáy lên đỉnh với vận tốc không đổi, đung đưa nhẹ; mờ dần ở hai đầu để không hiện/biến đột ngột.
      for (const ember of embers) {
        const progress = (ember.offset + t * ember.speed) % 1;
        const fade = Math.sin(progress * Math.PI);
        const x = left + (ember.x + ember.drift * progress) * imageWidth
          + Math.sin(t * 0.8 + ember.phase) * ember.sway * scale;
        const y = top + (1.05 - progress * 1.1) * imageHeight;
        const flicker = 0.8 + 0.2 * Math.sin(t * 3 + ember.phase * 3);
        dot(fire, x, y, ember.size * 5 * scale + 2, fade * flicker);
      }

      // Ngọn nến: lay nhẹ bằng hai sin lệch nhịp, biên độ nhỏ để không nháy.
      for (const [i, candle] of CANDLES.entries()) {
        const glow = 0.75 + 0.15 * Math.sin(t * 2.1 + i * 1.7) + 0.1 * Math.sin(t * 3.4 + i);
        dot(fire, left + candle.x * scale, top + candle.y * scale, 34 * scale, glow * 0.55);
      }

      // Ánh sáng trắng ở bàn tay: "thở" đều chu kỳ 4 giây, kèm tia ngang/dọc như GIF mẫu.
      const breath = 0.5 - 0.5 * Math.cos(t * (Math.PI * 2) / 4);
      const level = 0.7 + 0.3 * breath;
      const hx = left + HAND.x * scale, hy = top + HAND.y * scale;
      dot(white, hx, hy, (150 + 40 * breath) * scale, level * 0.45);
      dot(white, hx, hy, (34 + 8 * breath) * scale, level);
      context!.globalAlpha = level * 0.7;
      const ray = (90 + 30 * breath) * scale, thin = 2.5 * scale;
      for (const [w, h] of [[ray, thin], [thin, ray * 0.7]]) {
        context!.drawImage(white, hx - w, hy - h, w * 2, h * 2);
      }
      context!.globalAlpha = 1;
    }

    function loop(time: number) {
      draw(time);
      frame = requestAnimationFrame(loop);
    }

    function start() {
      cancelAnimationFrame(frame);
      // Giảm chuyển động: vẽ một khung tĩnh (vẫn có ánh sáng ở tay), không chạy vòng lặp.
      if (motion.matches) draw(0);
      else frame = requestAnimationFrame(loop);
    }

    function onResize() {
      resize();
      if (motion.matches) draw(0);
    }

    resize();
    start();
    addEventListener('resize', onResize);
    motion.addEventListener('change', start);
    return () => {
      cancelAnimationFrame(frame);
      removeEventListener('resize', onResize);
      motion.removeEventListener('change', start);
    };
  }, []);

  // requestAnimationFrame tự dừng khi tab ẩn nên không cần nghe visibilitychange.
  return <div className="login-backdrop" aria-hidden="true">
    <img src={IMAGE} alt="" />
    <canvas ref={canvas} />
  </div>;
}
