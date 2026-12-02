import { Suspense, lazy, useEffect, useRef } from 'react';
import type { Turn } from '../api/types';
import SourceList from './SourceList';
import SourceContent from './SourceContent';
import StatTable from './StatTable';
import AnswerImages from './AnswerImages';

// Markdown nằm ở chunk riêng (xem AnswerBody.tsx). Bắt đầu tải ngay khi có lượt hỏi đầu tiên,
// trong lúc chờ backend trả lời, nên thường đã sẵn khi câu trả lời về.
const loadAnswerBody = () => import('./AnswerBody');
const AnswerBody = lazy(loadAnswerBody);

export default function MessageList({ turns, busy, onRetry, onClarify }: {
  turns: Turn[]; busy: boolean; onRetry: (turn: Turn) => void; onClarify: (query: string) => void;
}) {
  const bottom = useRef<HTMLDivElement>(null);
  const last = turns.at(-1);
  useEffect(() => { void loadAnswerBody(); }, []);
  useEffect(() => { bottom.current?.scrollIntoView({ block: 'end' }); }, [turns.length, last?.pending]);
  return <div className="messages" aria-label="Nội dung trò chuyện">
    {turns.map((turn) => <section className="turn" key={turn.id} aria-label="Một lượt hỏi đáp">
      <div className="user-message"><span className="message-author">Ashen One</span><p>{turn.question}</p></div>
      <div className="assistant-message menu-frame">
        <span className="frame-backdrop" aria-hidden="true" />
        <h2 className="assistant-heading"><img src="/darksign.png" alt="" width="28" height="28" /><span className="wordmark">ASHEN WAN</span></h2>
        {turn.pending && <div className="thinking" role="status"><img className="thinking-mark" src="/ui/ds3/bonfire.png" alt="" width="64" height="45" />Đang nhen lửa....</div>}
        {turn.error && <div className="request-error" role="alert"><p>{turn.error}</p>
          <button type="button" disabled={busy} onClick={() => onRetry(turn)}>Thử lại</button></div>}
        {turn.response && <>
          {turn.response.needs_clarification && <p className="response-notice">Cần làm rõ câu hỏi</p>}
          {!turn.response.needs_clarification && turn.response.insufficient_evidence && <p className="response-notice">
            {turn.response.unverified ? 'Không xác minh được nguồn' : 'Chưa đủ bằng chứng'}</p>}
          <Suspense fallback={<div className="answer-body"><p>{turn.response.answer}</p></div>}>
            <AnswerBody answer={turn.response.answer} sources={turn.response.sources} turnId={turn.id} />
          </Suspense>
          {turn.response.needs_clarification && <div className="clarification">
            <p>Hãy viết lại đầy đủ tên đối tượng và điều kiện trong câu hỏi tiếp theo.</p>
            {turn.response.clarification_options.map((option) => <button type="button" key={`${option.table_name}-${option.name}`}
              disabled={busy} onClick={() => onClarify(`${option.name}: ${turn.question}`)}>{option.name}</button>)}
          </div>}
          {turn.response.warnings.length > 0 && <details className="warnings"><summary>Lưu ý tra cứu</summary>
            <ul>{turn.response.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></details>}
          <AnswerImages images={turn.response.images} />
          <StatTable rows={turn.response.stats} />
          <SourceList sources={turn.response.sources} turnId={turn.id} />
          <SourceContent sources={turn.response.sources} />
        </>}
      </div>
    </section>)}
    <div ref={bottom} />
  </div>;
}
