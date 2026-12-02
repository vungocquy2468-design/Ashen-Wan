import { useEffect, useRef } from 'react';
import { safeSourceUrl } from '../api/client';
import type { Source } from '../api/types';
import { sourceIcon } from '../ui/icons';

export default function SourceDialog({ source, dialogId, onClose }: {
  source: Source | null; dialogId: string; onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const backdropPressed = useRef(false);
  useEffect(() => {
    if (source && !dialog.current?.open) {
      opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      dialog.current?.showModal();
      heading.current?.focus({ preventScroll: true });
    } else if (!source && dialog.current?.open) dialog.current.close();
  }, [source]);
  const outside = (element: HTMLDialogElement, x: number, y: number) => {
    const rect = element.getBoundingClientRect();
    return x < rect.left || x > rect.right || y < rect.top || y > rect.bottom;
  };
  const url = safeSourceUrl(source?.source_url ?? '');
  return <dialog ref={dialog} id={dialogId} className="citation-dialog" aria-modal="true"
    onPointerDown={(event) => {
      backdropPressed.current = event.target === event.currentTarget && outside(event.currentTarget, event.clientX, event.clientY);
    }}
    onPointerCancel={() => { backdropPressed.current = false; }}
    onClick={(event) => {
      if (backdropPressed.current && event.target === event.currentTarget && outside(event.currentTarget, event.clientX, event.clientY)) dialog.current?.close();
      backdropPressed.current = false;
    }}
    onKeyDown={(event) => {
      if (event.key !== 'Tab') return;
      const items = [...event.currentTarget.querySelectorAll<HTMLElement>('button, a[href], [tabindex="0"]')];
      const first = items[0], last = items.at(-1);
      if (event.shiftKey && (document.activeElement === first || document.activeElement === heading.current)) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    }}
    aria-labelledby={`${dialogId}-title`} aria-describedby={`${dialogId}-hint`} onClose={() => {
      backdropPressed.current = false;
      onClose();
      opener.current?.focus({ preventScroll: true });
    }}>
    {source && <>
      <header className="citation-dialog-header">
        <h3 ref={heading} id={`${dialogId}-title`} tabIndex={-1}>Nguồn tham khảo <span className="source-number">[{source.id}]</span></h3>
      </header>
      <p className="sr-only" id={`${dialogId}-hint`}>Nhấn Escape hoặc bấm bên ngoài hộp để đóng.</p>
      <p className="citation-source-name"><img className="source-icon" src={sourceIcon(source.table_name)} alt="" width="32" height="32" />{source.entity_name}</p>
      <blockquote className="citation-excerpt" tabIndex={0}>{source.text}</blockquote>
      {url && <a className="citation-source-link" href={url} target="_blank" rel="noopener noreferrer">
        Mở trang nguồn <span aria-hidden="true">↗</span><span className="sr-only"> (tab mới)</span>
      </a>}
    </>}
  </dialog>;
}
