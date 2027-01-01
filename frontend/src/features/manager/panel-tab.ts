import { OPEN_TAB, TAB } from '../../components/ui/tab-look'

/**
 * One tab of the manager's panel (`ManagerTabs`, `AssistantTab`): in the bar at the bottom of a phone as every `TAB`, in
 * the row under the header on a computer with the icon beside the word and the bar under it. There are five on a phone,
 * so below 400 px their words are a step smaller than the employee's four.
 */
export const PANEL_TAB =
  `${TAB} max-[399px]:text-[length:min(var(--text-xs),5vw)] ` +
  'md:min-h-11 md:flex-row md:gap-1.5 md:rounded-t-sm md:px-2 md:py-0 md:text-sm md:whitespace-nowrap ' +
  'lg:px-2.5 lg:text-base ' +
  'md:before:inset-x-0 md:before:top-auto md:before:bottom-0 md:before:rounded-none'

export const OPEN_PANEL_TAB = `${OPEN_TAB} md:bg-accent-soft`
