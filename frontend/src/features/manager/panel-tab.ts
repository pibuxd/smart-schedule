import { OPEN_TAB, TAB } from '../../components/ui/tab-look'

/**
 * One tab of the manager's panel (`ManagerTabs`, `AssistantTab`): in the bar at the bottom of a phone as every `TAB`, in
 * the row under the header on a computer with the bar under the word. There are five on a phone, so below 400 px their
 * words are a step smaller than the employee's four.
 * The row is never broken into two: how large the words are and whether they have icons (`PANEL_ICON`) depends on the
 * width of the row itself, because the open chat takes a third of the window.
 */
export const PANEL_TAB =
  `${TAB} max-[399px]:text-[length:min(var(--text-xs),5vw)] ` +
  'md:min-h-11 md:flex-row md:gap-1.5 md:rounded-t-sm md:px-2 md:py-0 md:text-sm md:whitespace-nowrap ' +
  'md:@min-[50rem]:text-base md:@min-[61rem]:px-2.5 ' +
  'md:before:inset-x-0 md:before:top-auto md:before:bottom-0 md:before:rounded-none'

export const PANEL_ICON = 'md:hidden md:@min-[61rem]:block md:size-5'

export const OPEN_PANEL_TAB = `${OPEN_TAB} md:bg-accent-soft`

export const CLOSED_PANEL_TAB = 'text-ink-muted md:hover:bg-paper md:hover:text-ink'
