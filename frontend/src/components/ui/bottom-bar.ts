/**
 * Where a strip that stays on screen while scrolling (`sticky`) stops: above the bar of tabs at the bottom of a phone,
 * at the edge on a wider screen and on a phone lying on its side, where the tabs are at the top of the page (`TabBar`).
 */
export const ABOVE_BOTTOM_BAR = 'bottom-(--bottom-bar)'

/**
 * For the manager's page on a computer: room at the right edge for the assistant's round button (56 px and 16 px on each
 * side), which covered the buttons at the ends of rows. On a wide screen the page is narrower than the window, so the
 * margin has that room already. `--fab-room` is set while the button is on the screen (`AssistantDrawerProvider`).
 */
export const CLEAR_OF_FAB = 'md:pr-[max(1rem,calc(1rem+var(--fab-room,0px)-max(0px,(100vw-var(--wide))/2)))]'
