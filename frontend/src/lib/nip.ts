/** "1234563218" → "123-456-32-18" */
export const nipText = (nip: string) => nip.replace(/^(\d{3})(\d{3})(\d{2})(\d{2})$/, '$1-$2-$3-$4')
