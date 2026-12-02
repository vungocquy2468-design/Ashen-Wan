import { useEffect, useId, useRef, useState } from 'react';
import type { AnswerImage } from '../api/types';

function ImageFigure({ image, onOpen }: { image: AnswerImage; onOpen: (image: AnswerImage) => void }) {
  const [failed, setFailed] = useState(false);
  return <figure className="answer-image">
    <button type="button" className="image-thumbnail" disabled={failed}
      aria-label={`Phóng to ảnh ${image.entity_name}`} onClick={() => onOpen(image)}>
      {failed ? <span className="image-unavailable">Không tải được ảnh</span>
        : <img src={image.media_url} alt={image.entity_name} width={image.width} height={image.height}
          loading="lazy" decoding="async" onError={() => setFailed(true)} />}
    </button>
    <figcaption><p className="image-caption">{image.caption}</p>
      <p className="image-credit">{image.credit}</p>
      <a className="image-source" href={image.source_page_url} target="_blank" rel="noopener noreferrer">Nguồn ảnh ↗</a>
    </figcaption>
  </figure>;
}

/** Ảnh nhận diện tách khỏi Markdown; URL chỉ đi qua hợp đồng media của API. */
export default function AnswerImages({ images = [] }: { images?: AnswerImage[] }) {
  const [expanded, setExpanded] = useState(false);
  const [active, setActive] = useState<AnswerImage | null>(null);
  const [failedLarge, setFailedLarge] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const headingId = useId();
  const dialogHeadingId = useId();
  useEffect(() => {
    if (active && !dialog.current?.open) dialog.current?.showModal();
    else if (!active && dialog.current?.open) dialog.current.close();
  }, [active]);
  if (!images.length) return null;
  const open = (image: AnswerImage) => { setFailedLarge(false); setActive(image); };
  return <section className="answer-images" aria-labelledby={headingId}>
    <h3 id={headingId}>Ảnh minh họa</h3>
    <div className="answer-image-grid">
      {(expanded ? images : images.slice(0, 4)).map((image) => <ImageFigure key={image.image_id} image={image} onOpen={open} />)}
    </div>
    {images.length > 4 && <button type="button" className="image-more" aria-expanded={expanded}
      onClick={() => setExpanded(!expanded)}>{expanded ? 'Thu gọn ảnh' : `Xem thêm ${images.length - 4} ảnh`}</button>}
    <dialog ref={dialog} className="image-dialog" aria-labelledby={dialogHeadingId} onClose={() => setActive(null)}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return;
        const rect = event.currentTarget.getBoundingClientRect();
        if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom)
          event.currentTarget.close();
      }}>
      {active && <>
        <header className="image-dialog-header"><h3 id={dialogHeadingId}>{active.entity_name}</h3>
          <button type="button" autoFocus onClick={() => dialog.current?.close()} aria-label="Đóng ảnh">Đóng ×</button></header>
        {failedLarge ? <p className="image-unavailable" role="status">Không tải được ảnh</p>
          : <img className="image-full" src={active.media_url} alt={active.caption} width={active.width} height={active.height}
            onError={() => setFailedLarge(true)} />}
        <p className="image-caption">{active.caption}</p><p className="image-credit">{active.credit}</p>
        <a className="image-source" href={active.source_page_url} target="_blank" rel="noopener noreferrer">Nguồn ảnh ↗</a>
      </>}
    </dialog>
  </section>;
}
