import { safeSourceUrl } from '../api/client';
import type { Source } from '../api/types';
import { sourceIcon } from '../ui/icons';

export default function SourceList({ sources, turnId }: { sources: Source[]; turnId: string }) {
  if (!sources.length) return null;
  return <details className="sources source-disclosure" aria-label="Nguồn tham khảo">
    <summary className="source-section-toggle"><h3>Nguồn tham khảo <span>{sources.length}</span></h3>
      <span className="section-chevron" aria-hidden="true">⌄</span></summary>
    <div className="source-items">{sources.map((source) => <details key={source.id} id={`source-${turnId}-${source.id}`} tabIndex={-1}>
      <summary><span className="source-number">[{source.id}]</span>
        <img className="source-icon" src={sourceIcon(source.table_name)} alt="" width="32" height="32" /><span>{source.entity_name}</span>
        <span className="source-chevron" aria-hidden="true">⌄</span></summary>
      <div className="source-content">
        <blockquote>{source.text}</blockquote>
        {safeSourceUrl(source.source_url) && <a href={safeSourceUrl(source.source_url)} target="_blank" rel="noopener noreferrer">
          Mở trang nguồn <span aria-hidden="true">↗</span><span className="sr-only"> (tab mới)</span>
        </a>}
      </div>
    </details>)}</div>
  </details>;
}
