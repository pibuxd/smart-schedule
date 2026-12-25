/** Text to search in or for: small letters without marks, so "zajac" finds "Zając" and "lukasz" finds "Łukasz". */
export function searchable(text: string): string {
  return text.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/ł/g, 'l')
}
