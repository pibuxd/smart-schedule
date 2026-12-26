/**
 * Where a strip that stays on screen while scrolling (`sticky`) stops: above the bar of tabs at the bottom of a phone,
 * at the edge on a wider screen and on a phone lying on its side, where the tabs are at the top of the page.
 */
export const ABOVE_BOTTOM_BAR =
  'bottom-[calc(65px+env(safe-area-inset-bottom))] md:bottom-0 [@media(max-height:500px)]:bottom-0'
