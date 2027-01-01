/**
 * One tab of a `TabBar`: the icon (24 px) over the word, for a link and for the button that opens the assistant. Large
 * text grows only as far as the narrowest words of five tabs still fit next to each other (5 % of the width).
 */
export const TAB =
  'relative flex min-h-16 min-w-0 cursor-pointer flex-col items-center justify-center gap-0.5 px-0.5 py-2 text-center ' +
  'text-[length:min(var(--text-sm),5vw)] leading-tight font-semibold no-underline ' +
  'before:absolute before:inset-x-[22%] before:top-0 before:h-1 before:rounded-b-sm'

/** The open tab: blue words, a bar above them and a filled icon, so it is seen by its shape too. */
export const OPEN_TAB = 'text-accent before:bg-accent [&_svg]:fill-accent-soft'
