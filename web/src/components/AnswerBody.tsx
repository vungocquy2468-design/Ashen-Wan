import { Children, memo, type ReactNode } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { safeSourceUrl } from '../api/client';
import type { Source } from '../api/types';

/** Đổi "[2]" trong chữ thành nút nhảy tới nguồn số 2 (chỉ khi nguồn đó có thật). */
function CitedText({ children, sources, turnId }: { children: ReactNode; sources: Source[]; turnId: string }) {
  return <>{Children.map(children, (child) => typeof child === 'string'
    ? child.split(/(\[\d+\])/g).map((part, index) => {
      const id = /^\[(\d+)\]$/.exec(part)?.[1];
      if (!id || !sources.some((source) => source.id === Number(id))) return part;
      const targetId = `source-${turnId}-${id}`;
      return <a className="citation" key={index} href={`#${targetId}`} aria-label={`Xem nguồn ${id}`}
        onClick={(event) => {
          event.preventDefault();
          const target = document.getElementById(targetId);
          if (target instanceof HTMLDetailsElement) {
            const group = target.closest('details.sources');
            if (group instanceof HTMLDetailsElement) group.open = true;
            target.open = true;
            target.focus();
            target.scrollIntoView({ block: 'nearest' });
          }
        }}>{part}</a>;
    }) : child)}</>;
}

/**
 * Thân câu trả lời dạng Markdown. Tách file riêng để react-markdown + remark-gfm (phần lớn bundle JS)
 * chỉ tải khi đã có cuộc trò chuyện (MessageList tải lười), màn chào mở nhanh hơn.
 * memo: gõ phím ở ô nhập làm ChatPage render lại nhưng không phân tích lại Markdown của mọi câu trả lời,
 * vì `answer`/`sources` giữ nguyên tham chiếu cho đến khi lượt đó nhận câu trả lời mới.
 */
export default memo(function AnswerBody({ answer, sources, turnId }: { answer: string; sources: Source[]; turnId: string }) {
  return <div className="answer-body"><Markdown remarkPlugins={[remarkGfm]} skipHtml components={{
    h1: ({ children }) => <h3>{children}</h3>,
    h2: ({ children }) => <h3>{children}</h3>,
    h3: ({ children }) => <h4>{children}</h4>,
    p: ({ children }) => <p><CitedText sources={sources} turnId={turnId}>{children}</CitedText></p>,
    li: ({ children }) => <li><CitedText sources={sources} turnId={turnId}>{children}</CitedText></li>,
    a: ({ href, children }) => {
      const url = safeSourceUrl(href ?? '');
      return url ? <a href={url} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>;
    },
    img: ({ alt }) => <span>{alt ? `[Hình minh họa: ${alt}]` : '[Hình minh họa]'}</span>,
    table: ({ children }) => <div className="table-scroll"><table>{children}</table></div>,
  }}>{answer}</Markdown></div>;
});
