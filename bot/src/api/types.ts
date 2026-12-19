export interface ChatSource {
  id: number;
  entity_name: string;
  source_url: string;
}

export interface ChatStat {
  entity: string;
  level: string;
  infusion: string;
  attributes: Record<string, string>;
}

export interface ChatImage {
  entity_name: string;
  media_url: string;
  caption: string;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
  stats: ChatStat[];
  warnings: string[];
  images: ChatImage[];
  discord_remaining: number | null;
}
