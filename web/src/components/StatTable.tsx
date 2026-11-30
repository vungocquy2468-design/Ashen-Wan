import { safeSourceUrl } from '../api/client';
import type { StatRow } from '../api/types';

/** Tên kèm cấp/infusion: "Claymore Heavy +10". */
function rowName(row: StatRow): string {
  return [row.entity, row.infusion !== 'Physical' ? row.infusion : '', row.level].filter(Boolean).join(' ');
}

/** Nhóm theo loại dữ liệu (vũ khí, giáp, phép…) vì mỗi loại có cột riêng; giữ thứ tự backend trả. */
function groupByTable(rows: StatRow[]): StatRow[][] {
  const groups = new Map<string, StatRow[]>();
  for (const row of rows) {
    const group = groups.get(row.table);
    if (group) group.push(row); else groups.set(row.table, [row]);
  }
  return [...groups.values()];
}

/** Bảng chỉ số do backend đọc thẳng từ database (không qua Gemini), mỗi dòng có nguồn. */
export default function StatTable({ rows }: { rows: StatRow[] }) {
  if (!rows.length) return null;
  return <section className="stats" aria-label="Bảng chỉ số">
    <h3>Thông số <span>{rows.length}</span></h3>
    {groupByTable(rows).map((group) => {
      const labels = [...new Set(group.flatMap((row) => Object.keys(row.attributes)))];
      return <div className="table-scroll" key={group[0].table}><table>
        <thead><tr><th scope="col">Đối tượng</th>{labels.map((label) => <th scope="col" key={label}>{label}</th>)}
          <th scope="col">Nguồn</th></tr></thead>
        <tbody>{group.map((row) => {
          const url = safeSourceUrl(row.source_url);
          return <tr key={`${row.entity}-${row.level}-${row.infusion}`}>
            <th scope="row">{rowName(row)}</th>
            {labels.map((label) => <td key={label}>{row.attributes[label] ?? '–'}</td>)}
            <td>{url ? <a href={url} target="_blank" rel="noopener noreferrer">Mở<span className="sr-only"> trang nguồn (tab mới)</span> ↗</a> : '–'}</td>
          </tr>;
        })}</tbody>
      </table></div>;
    })}
  </section>;
}
