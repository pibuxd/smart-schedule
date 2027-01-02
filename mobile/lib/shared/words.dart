// Polish counts, as in the website's `features/manager/words.ts`.

/// `countWords(3, 'prośba', 'prośby', 'próśb')` is "3 prośby" (1, 2–4 except 12–14, the rest).
String countWords(int n, String one, String few, String many) {
  if (n == 1) return '1 $one';
  final last = n % 10;
  final teen = n % 100 >= 12 && n % 100 <= 14;
  return '$n ${last >= 2 && last <= 4 && !teen ? few : many}';
}

/// "1 osoba", "3 osoby", "5 osób"
String peopleWords(int n) => countWords(n, 'osoba', 'osoby', 'osób');

/// "1 zmiana", "3 zmiany", "5 zmian"
String shiftsWords(int n) => countWords(n, 'zmiana', 'zmiany', 'zmian');
