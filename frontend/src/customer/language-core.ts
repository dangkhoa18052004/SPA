export type Language = 'vi' | 'en';
export type Translations = Record<string, string>;
export const normalizeText = (text: string) => text.normalize('NFC').replace(/\s+/g, ' ').trim();
const escapeRegex = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** Whole phrases first; fragments cover counts/dates and API-generated sentences. */
export function translator(messages: Translations) {
  const exact = new Map(Object.entries(messages).map(([vi, en]) => [normalizeText(vi).toLocaleLowerCase('vi'), en]));
  const keys = [...exact.keys()].filter(Boolean).sort((a, b) => b.length - a.length);
  const pattern = keys.length ? new RegExp(`(?<![\\p{L}\\p{N}])(?:${keys.map(escapeRegex).join('|')})(?![\\p{L}\\p{N}])`, 'giu') : null;
  const translated = (source: string) => {
    const value = exact.get(source.toLocaleLowerCase('vi')) || source;
    return source === source.toLocaleUpperCase('vi') && source !== source.toLocaleLowerCase('vi') ? value.toUpperCase() : value;
  };
  const convert = (text: string): string => {
    if (exact.has(text.toLocaleLowerCase('vi'))) return translated(text);
    // Keep the complete service/package name intact inside an action label.
    const action = text.match(/^(Đặt lịch|Xem chi tiết|Chi tiết|Ảnh dịch vụ|Ảnh|Góc của ảnh|Tiếp tục thanh toán|Xóa ảnh) (.+)$/iu);
    if (action) return `${translated(action[1])} ${convert(action[2])}`;
    return pattern ? text.replace(pattern, translated) : text;
  };
  return (source: string, language: Language = 'en') => {
    if (language === 'vi') return source;
    const text = normalizeText(source);
    const dated = text.replace(/Ngày (\d{1,2}) tháng (\d{1,2}) năm (\d{4})/giu, (_, day, month, year) => {
      const name = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][Number(month)-1];
      return name ? `${day} ${name} ${year}` : `${day}/${month}/${year}`;
    });
    const value = convert(dated);
    return source.replace(/\S[\s\S]*\S|\S/u, value);
  };
}
