import { cn } from '../../lib/cn'
import { SMALL_BUTTON } from './button-look'
import { inputClass } from './field'

// What opens our own list (`Select`) or calendar (`DatePicker`), and the box that opens under it. A plain `<select>` or
// `<input type="date">` opens the system's own: other colours, other letters, dark on some computers.

/** `button`: raised, among the buttons of a header. `field`: flat, among the fields of a form. */
export const openerLook = {
  button: cn(
    SMALL_BUTTON,
    'group/opener min-w-0 shrink justify-between gap-1.5 text-base text-ink',
    // Pressed in for as long as its list is open.
    'data-[state=open]:translate-y-[3px] data-[state=open]:bg-accent-soft data-[state=open]:shadow-none',
  ),
  field: cn(
    inputClass,
    'group/opener flex min-w-0 cursor-pointer items-center justify-between gap-2 text-left select-none',
    'hover:bg-accent-wash disabled:cursor-not-allowed disabled:hover:bg-paper data-[state=open]:border-accent',
  ),
}

export const POPUP = 'popup z-50 rounded-md border-2 border-control bg-surface shadow-menu'
