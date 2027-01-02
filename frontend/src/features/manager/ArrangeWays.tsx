import { MoveHorizontal, Shuffle, Wand2 } from 'lucide-react'
import { useState, type ReactNode, type RefObject } from 'react'

import type { GenerationRunOut } from '../../api/generated/model'
import type { MenuItem } from '../../components/ui/menu'
import { ArrangeSheet, type ArrangeTarget } from './ArrangeSchedule'
import { FlexSheet } from './ArrangeWithFlex'

/**
 * The three ways to arrange a period that has a schedule already, each with what it gives: `items` for a menu, `sheets`
 * for the window of the chosen one (it asks before anything starts). `working`: where the arranging then shows.
 */
export function useArrangeWays({
  target,
  onStarted,
  working,
}: {
  target: ArrangeTarget
  onStarted: (runs: GenerationRunOut[]) => void
  working?: RefObject<HTMLElement | null>
}): { items: MenuItem[]; sheets: ReactNode } {
  const [chosen, setChosen] = useState<'again' | 'different' | 'flex' | null>(null)
  const close = (open: boolean) => !open && setChosen(null)
  return {
    items: [
      {
        label: 'Ułóż od nowa',
        hint: 'Jeszcze raz najlepszy grafik przy obecnych zasadach i dyspozycjach.',
        icon: Wand2,
        onSelect: () => setChosen('again'),
      },
      {
        label: 'Ułóż inaczej',
        hint: 'Co trzecia zmiana dostanie inną osobę niż w poprzednich wersjach.',
        icon: Shuffle,
        onSelect: () => setChosen('different'),
      },
      {
        label: 'Ułóż z widełkami',
        hint: 'Godziny zmian mogą się przesunąć, żeby ktoś mógł wziąć te bez obsady.',
        icon: MoveHorizontal,
        onSelect: () => setChosen('flex'),
      },
    ],
    sheets: (
      <>
        <ArrangeSheet
          open={chosen === 'again' || chosen === 'different'}
          onOpenChange={close}
          targets={[target]}
          different={chosen === 'different'}
          onStarted={onStarted}
          returnFocus={working}
        />
        {chosen === 'flex' && (
          <FlexSheet onOpenChange={close} target={target} onStarted={onStarted} returnFocus={working} />
        )}
      </>
    ),
  }
}
