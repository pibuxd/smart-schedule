import { cva, type VariantProps } from 'class-variance-authority'

import { cn } from '../../lib/cn'

// shadcn/ui-style button, styled only with the Grafikomat tokens. Every kind is a box that stands on a darker edge and
// sinks into it while pressed (spec "Przyciski odróżnione od tekstu", 25.12.2026): the main one filled, `secondary`
// framed in blue, `quiet` framed in grey (once underlined words, which older people took for text). Underlined words
// are only links in the run of text (`<a>`/`<Link>`), never a button.
export const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 rounded-md border-2 px-4 text-base font-semibold ' +
    'cursor-pointer select-none transition-[translate,box-shadow,background-color] duration-(--dur-press) ' +
    'active:translate-y-[3px] active:shadow-none ' +
    // Pressed, the box leaves the pointer that caught its top edge; this strip keeps the click on the button.
    "active:before:absolute active:before:-inset-x-0.5 active:before:-top-2 active:before:h-2 active:before:content-[''] " +
    'disabled:cursor-not-allowed disabled:opacity-60 disabled:shadow-none',
  {
    variants: {
      variant: {
        primary:
          'border-accent bg-accent text-accent-ink shadow-edge-main hover:bg-accent-strong hover:border-accent-strong',
        secondary: 'border-accent bg-surface text-accent shadow-edge-accent hover:bg-accent-wash',
        quiet: 'border-control bg-surface text-accent shadow-edge hover:bg-accent-wash',
        danger: 'border-cannot bg-surface text-cannot shadow-edge-cannot hover:bg-cannot-soft',
      },
      size: {
        main: 'min-h-(--touch-main)',
        normal: 'min-h-(--touch)',
      },
      wide: { true: 'w-full', false: '' },
    },
    defaultVariants: { variant: 'primary', size: 'main', wide: false },
  },
)

/** The same look for a `<Link>` that does what a button does (opens the screen a notification is about). */
export function buttonLook(look: VariantProps<typeof buttonVariants> = {}) {
  return buttonVariants(look)
}

/** A quiet button for a row of them: the header, the menus, a retry inside a sentence. */
export const SMALL_BUTTON = cn(
  buttonVariants({ variant: 'quiet', size: 'normal' }),
  'shrink-0 px-2.5 text-sm whitespace-nowrap no-underline',
)

/**
 * A helper button: an example question for the assistant, "Jak działa asystent", the history of something (spec
 * "Przyciski odróżnione od tekstu"). Still a box on an edge, but low, thin and with black words, so it does not compete
 * with what the screen is for. `after:` widens what a finger hits by 5 px up and down (34 px drawn, 44 px to tap), so
 * rows of them stand `gap-y-2.5` apart.
 */
export const HELPER_BUTTON = cn(
  'relative inline-flex min-h-(--touch-helper) cursor-pointer items-center gap-1.5 rounded-md border border-control',
  'bg-surface px-2.5 text-left text-sm font-normal text-ink shadow-edge-helper select-none',
  'transition-[translate,box-shadow,background-color] duration-(--dur-press) hover:bg-accent-wash',
  "after:absolute after:-inset-x-px after:-inset-y-[5px] after:content-['']",
  'active:translate-y-[2px] active:shadow-none',
  'disabled:cursor-not-allowed disabled:opacity-60 disabled:shadow-none',
)
