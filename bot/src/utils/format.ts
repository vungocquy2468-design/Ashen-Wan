import { EmbedBuilder } from "discord.js";
import type { ChatResponse } from "../api/types.js";

export function chatErrorMessage(status: number): string {
  return status === 423 ? "Lệnh /ask đang tắt. Dùng /help để xem chế độ hỏi đáp hiện tại."
    : status === 403 ? "Bạn chưa có quyền hỏi đáp trong giai đoạn thử nghiệm."
    : status === 429 ? "Bạn đã chạm hạn mức hỏi. Hãy thử lại sau."
    : "Ashen Wan chưa thể trả lời lúc này. Hãy thử lại sau.";
}

function sourceLink(value: string): string | undefined {
  try {
    const url = new URL(value);
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) return;
    return `<${url.href}>`;
  } catch {
    return;
  }
}

export function messageParts(text: string, limit = 1900): string[] {
  const parts: string[] = [];
  let remaining = text.trim();
  while (remaining.length > limit) {
    let split = Math.max(remaining.lastIndexOf("\n", limit), remaining.lastIndexOf(" ", limit));
    if (split < limit / 2) split = limit;
    if (/[\uD800-\uDBFF]/u.test(remaining[split - 1])) split--;
    parts.push(remaining.slice(0, split).trimEnd());
    remaining = remaining.slice(split).trimStart();
  }
  if (remaining) parts.push(remaining);
  return parts;
}

export function formatAnswer(response: ChatResponse): string[] {
  const lines = [response.answer || "Chưa có phản hồi từ Ashen Wan."];
  if (response.stats.length) {
    lines.push("", "**Thông số**");
    for (const row of response.stats) {
      lines.push(`**${[row.entity, row.infusion, row.level].filter(Boolean).join(" ")}**`);
      lines.push(Object.entries(row.attributes).map(([name, value]) => `${name}: ${value}`).join(" · "));
    }
  }
  const links = response.sources.flatMap((source) => {
    const url = sourceLink(source.source_url);
    return url ? [`[${source.id}] ${source.entity_name} — ${url}`] : [];
  });
  if (links.length) lines.push("", "**Nguồn**", ...links);
  if (response.warnings.length) lines.push("", "**Lưu ý**", ...response.warnings);
  if (response.discord_remaining !== null) {
    lines.push("", `Lượt hỏi còn hôm nay: ${response.discord_remaining}`);
  }
  return messageParts(lines.join("\n"));
}

export function imageEmbeds(response: ChatResponse, publicUrl: URL): EmbedBuilder[] {
  return response.images.slice(0, 10)
    .filter((image) => /^\/api\/media\/[0-9a-f]{64}$/.test(image.media_url))
    .map((image) => new EmbedBuilder()
      .setImage(new URL(image.media_url, publicUrl).href)
      .setDescription(image.caption.slice(0, 300)));
}
