// Icon vật phẩm DS3 đã thu nhỏ 128px trong public/ui/ds3/icons/ (nguồn: suu-tap, xem README).
const base = '/ui/ds3/icons';

export const icon = (name: string) => `${base}/${name}.png`;

/**
 * Danh mục ở thanh bên; bấm một ô sẽ mở các câu hỏi mẫu, bấm câu hỏi thì gửi luôn.
 * Tên đối tượng trong câu hỏi đã đối chiếu có trong data/categories_vs1/*.csv.
 */
export const categories = [
  { label: 'Vũ khí', icon: 'claymore', questions: [
    'Claymore Heavy +10 có sát thương vật lý bao nhiêu?',
    'Uchigatana yêu cầu những chỉ số gì?',
    'Lothric Knight Sword lấy ở đâu?',
    'Dark Sword có kỹ năng gì?',
  ] },
  { label: 'Khiên', icon: 'lothric-knight-shield', questions: [
    "Havel's Greatshield tìm ở đâu?",
    'Grass Crest Shield có tác dụng gì?',
    'Lothric Knight Shield chặn được bao nhiêu sát thương vật lý?',
  ] },
  { label: 'Giáp', icon: 'lothric-knight-helm', questions: [
    'Lothric Knight Armor Set gồm những món nào?',
    'Fire Keeper Robe tìm ở đâu?',
    "Havel's Helm nặng bao nhiêu?",
  ] },
  { label: 'Nhẫn', icon: 'ring-of-favor', questions: [
    'Ring of Favor tăng những chỉ số nào?',
    'Chloranthy Ring có tác dụng gì?',
    "Havel's Ring tìm ở đâu?",
  ] },
  { label: 'Phép', icon: 'soul-arrow', questions: [
    'Soul Arrow cần bao nhiêu Intelligence?',
    'Great Heal hồi bao nhiêu máu?',
    'Mua Fireball ở đâu?',
  ] },
  { label: 'Vật phẩm', icon: 'estus-flask', questions: [
    'Estus Shard dùng để làm gì?',
    'Undead Bone Shard tìm ở đâu?',
    'Pale Tongue có công dụng gì?',
  ] },
  { label: 'NPC', icon: 'fire-keeper-soul', questions: [
    'Fire Keeper giúp Ashen One như thế nào?',
    'Siegward of Catarina xuất hiện ở những đâu?',
    'Hawkwood là ai?',
  ] },
  { label: 'Boss', icon: 'boss-soul', questions: [
    'Iudex Gundyr có bao nhiêu máu?',
    'Pontiff Sulyvahn ở khu vực nào?',
    'Abyss Watchers rơi ra những gì?',
    'Soul of Cinder là ai?',
  ] },
] as const;

/** Chọn icon nguồn theo tên bảng dữ liệu (data/categories_vs1/*.csv). */
export function sourceIcon(tableName: string): string {
  const table = tableName.toLowerCase();
  const rules: [RegExp, string][] = [
    [/weapon|infusion|reinforce/, 'claymore'],
    [/shield/, 'lothric-knight-shield'],
    [/armor/, 'lothric-knight-helm'],
    [/ring/, 'ring-of-favor'],
    [/sorcer/, 'soul-arrow'],
    [/miracle/, 'heal'],
    [/pyromanc|spell/, 'fireball'],
    [/npc|quest|covenant|ending|class|gift/, 'fire-keeper-soul'],
    [/boss|enem/, 'boss-soul'],
    [/location|object|prologue/, 'homeward-bone'],
    [/ammunition|item|consumable|key|soul/, 'estus-shard'],
  ];
  return icon(rules.find(([pattern]) => pattern.test(table))?.[1] ?? 'ember');
}
