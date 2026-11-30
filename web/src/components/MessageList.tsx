import { Children, useEffect, useRef, type ReactNode } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { safeSourceUrl } from '../api/client';
import type { Source, Turn } from '../api/types';
import SourceList from './SourceList';
import StatTable from './StatTable';
import { icon } from '../ui/icons';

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
          if (target instanceof HTMLDetailsElement) { target.open = true; target.focus(); target.scrollIntoView({ block: 'nearest' }); }
        }}>{part}</a>;
    }) : child)}</>;
}

export default function MessageList({ turns, busy, onRetry, onClarify }: {
  turns: Turn[]; busy: boolean; onRetry: (turn: Turn) => void; onClarify: (query: string) => void;
}) {
  const bottom = useRef<HTMLDivElement>(null);
  const last = turns.at(-1);
  useEffect(() => { bottom.current?.scrollIntoView({ block: 'end' }); }, [turns.length, last?.pending]);
  return <div className="messages" aria-label="Nội dung trò chuyện">
    {turns.map((turn) => <section className="turn" key={turn.id} aria-label="Một lượt hỏi đáp">
      <div className="user-message"><span className="message-author">Bạn</span><p>{turn.question}</p></div>
      <div className="assistant-message">
        <h2 className="assistant-heading"><img src="/darksign.png" alt="" width="28" height="28" /><span className="wordmark">ASHEN WAN</span></h2>
        {turn.pending && <div className="thinking" role="status"><img className="thinking-mark" src={icon('ember')} alt="" width="32" height="32" />Đang lần giở tư liệu…</div>}
        {turn.error && <div className="request-error" role="alert"><p>{turn.error}</p>
          <button type="button" disabled={busy} onClick={() => onRetry(turn)}>Thử lại</button></div>}
        {turn.response && <>
          {turn.response.needs_clarification && <p className="response-notice">Cần làm rõ câu hỏi</p>}
          {!turn.response.needs_clarification && turn.response.insufficient_evidence && <p className="response-notice">Chưa đủ bằng chứng</p>}
          <div className="answer-body"><Markdown remarkPlugins={[remarkGfm]} skipHtml components={{
            h1: ({ children }) => <h3>{children}</h3>,
            h2: ({ children }) => <h3>{children}</h3>,
            h3: ({ children }) => <h4>{children}</h4>,
            p: ({ children }) => <p><CitedText sources={turn.response!.sources} turnId={turn.id}>{children}</CitedText></p>,
            li: ({ children }) => <li><CitedText sources={turn.response!.sources} turnId={turn.id}>{children}</CitedText></li>,
            a: ({ href, children }) => safeSourceUrl(href ?? '')
              ? <a href={safeSourceUrl(href!)} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>,
            img: ({ alt }) => <span>{alt ? `[Hình minh họa: ${alt}]` : '[Hình minh họa]'}</span>,
            table: ({ children }) => <div className="table-scroll"><table>{children}</table></div>,
          }}>{turn.response.answer}</Markdown></div>
          {turn.response.needs_clarification && <div className="clarification">
            <p>Hãy viết lại đầy đủ tên đối tượng và điều kiện trong câu hỏi tiếp theo.</p>
            {turn.response.clarification_options.map((option) => <button type="button" key={`${option.table_name}-${option.name}`}
              disabled={busy} onClick={() => onClarify(`${option.name}: ${turn.question}`)}>{option.name}</button>)}
          </div>}
          {turn.response.warnings.length > 0 && <details className="warnings"><summary>Lưu ý tra cứu</summary>
            <ul>{turn.response.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></details>}
          <StatTable rows={turn.response.stats} />
          <SourceList sources={turn.response.sources} turnId={turn.id} />
        </>}
      </div>
    </section>)}
    <div ref={bottom} />
  </div>;
}
