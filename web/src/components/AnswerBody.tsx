import { Children, memo, useState, type ReactNode } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { safeSourceUrl } from '../api/client';
import type { Source } from '../api/types';
import SourceDialog from './SourceDialog';

/** Chỉ mở nguồn thuộc đúng câu trả lời khi người dùng bấm "[2]". */
function CitedText({ children, sources, dialogId, onSelect }: {
  children: ReactNode; sources: Source[]; dialogId: string; onSelect: (source: Source) => void;
}) {
  return <>{Children.map(children, (child) => typeof child === 'string'
    ? child.split(/(\[\d+\])/g).map((part, index) => {
      const id = /^\[(\d+)\]$/.exec(part)?.[1];
      const source = sources.find((source) => source.id === Number(id));
      if (!id || !source) return part;
      return <button type="button" className="citation" key={index} aria-label={`Xem nguồn ${id}`}
        aria-haspopup="dialog" aria-controls={dialogId} onClick={() => onSelect(source)}>{part}</button>;
    }) : child)}</>;
}

/**
 * Thân câu trả lời dạng Markdown. Tách file riêng để react-markdown + remark-gfm (phần lớn bundle JS)
 * chỉ tải khi đã có cuộc trò chuyện (MessageList tải lười), màn chào mở nhanh hơn.
 * memo: gõ phím ở ô nhập làm ChatPage render lại nhưng không phân tích lại Markdown của mọi câu trả lời,
 * vì `answer`/`sources` giữ nguyên tham chiếu cho đến khi lượt đó nhận câu trả lời mới.
 */
const MarkdownAnswer = memo(function MarkdownAnswer({ answer, sources, dialogId, onSelect }: {
  answer: string; sources: Source[]; dialogId: string; onSelect: (source: Source) => void;
}) {
  const cite = (children: ReactNode) => <CitedText sources={sources} dialogId={dialogId} onSelect={onSelect}>{children}</CitedText>;
  return <Markdown remarkPlugins={[remarkGfm]} skipHtml components={{
    h1: ({ children }) => <h3>{cite(children)}</h3>,
    h2: ({ children }) => <h3>{cite(children)}</h3>,
    h3: ({ children }) => <h4>{cite(children)}</h4>,
    h4: ({ children }) => <h4>{cite(children)}</h4>,
    h5: ({ children }) => <h5>{cite(children)}</h5>,
    h6: ({ children }) => <h6>{cite(children)}</h6>,
    p: ({ children }) => <p>{cite(children)}</p>,
    li: ({ children }) => <li>{cite(children)}</li>,
    strong: ({ children }) => <strong>{cite(children)}</strong>,
    em: ({ children }) => <em>{cite(children)}</em>,
    del: ({ children }) => <del>{cite(children)}</del>,
    td: ({ children }) => <td>{cite(children)}</td>,
    th: ({ children }) => <th>{cite(children)}</th>,
    a: ({ href, children }) => {
      const url = safeSourceUrl(href ?? '');
      return url ? <a href={url} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>;
    },
    img: ({ alt }) => <span>{alt ? `[Hình minh họa: ${alt}]` : '[Hình minh họa]'}</span>,
    table: ({ children }) => <div className="table-scroll"><table>{children}</table></div>,
  }}>{answer}</Markdown>;
});

export default memo(function AnswerBody({ answer, sources, turnId }: { answer: string; sources: Source[]; turnId: string }) {
  const [activeSource, setActiveSource] = useState<Source | null>(null);
  const dialogId = `citation-dialog-${turnId}`;
  return <>
    <div className="answer-body"><MarkdownAnswer answer={answer} sources={sources} dialogId={dialogId} onSelect={setActiveSource} /></div>
    <SourceDialog source={activeSource} dialogId={dialogId} onClose={() => setActiveSource(null)} />
  </>;
});
