import type { Source } from '../api/types';

export default function SourceContent({ sources }: { sources: Source[] }) {
  if (!sources.length) return null;
  return <details className="source-overview source-disclosure" aria-label="Trích nội dung từ các nguồn tham khảo">
    <summary className="source-section-toggle"><h3>Trích nội dung</h3>
      <span className="section-chevron" aria-hidden="true">⌄</span></summary>
    <div className="source-overview-body" lang="vi">{sources.map((source) =>
      source.text_vi?.trim() || `Chưa có bản dịch tiếng Việt cho nguồn [${source.id}].`).join('\n\n')}</div>
  </details>;
}
