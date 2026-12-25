import type { DndContextProps, UniqueIdentifier } from '@dnd-kit/core'

/** What a screen reader says while something is dragged; dnd-kit's own words are English. `how`: said at each handle. */
export function dragWords(nameOf: (id: UniqueIdentifier) => string, how = ''): DndContextProps['accessibility'] {
  return {
    screenReaderInstructions: { draggable: how },
    announcements: {
      onDragStart: ({ active }) => `Przenosisz: ${nameOf(active.id)}.`,
      onDragOver: ({ over }) => (over ? `Miejsce: ${nameOf(over.id)}.` : 'Poza listą.'),
      onDragEnd: ({ over }) => (over ? `Upuszczone. Miejsce: ${nameOf(over.id)}.` : 'Upuszczone poza listą. Nic się nie zmienia.'),
      onDragCancel: () => 'Przerwane. Nic się nie zmienia.',
    },
  }
}
