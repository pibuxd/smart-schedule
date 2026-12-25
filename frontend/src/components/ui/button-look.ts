import { cva, type VariantProps } from 'class-variance-authority'

// shadcn/ui-style button, styled only with the Grafikomat tokens. Every kind is a box that stands on a darker edge and
// sinks into it while pressed (spec "Przyciski odróżnione od tekstu", 25.12.2026): the main one filled, `secondary`
// framed in blue, `quiet` framed in grey (once underlined words, which older people took for text). Underlined words
// are only links in the run of text (`<a>`/`<Link>`), never a button.
export const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 rounded-md border-2 px-4 text-base font-semibold ' +
    'cursor-pointer select-none transition-[translate,box-shadow,background-color] duration-75 ' +
    'active:translate-y-[3px] active:shadow-none ' +
    'disabled:cursor-not-allowed disabled:opacity-60 disabled:shadow-none',
  {
    variants: {
      variant: {
        primary:
          'border-accent bg-accent text-accent-ink shadow-edge-main hover:bg-accent-strong hover:border-accent-strong',
        secondary: 'border-accent bg-surface text-accent shadow-edge-accent hover:bg-accent-soft',
        quiet: 'border-control bg-surface text-accent shadow-edge hover:bg-accent-soft',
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
