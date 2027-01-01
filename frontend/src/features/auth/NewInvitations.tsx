import { Link } from '@tanstack/react-router'

import type { MeOut } from '../../api/generated/model'
import { buttonLook } from '../../components/ui/button-look'
import { cn } from '../../lib/cn'
import { countWords } from '../manager/words'
import { useWaitingInvitationsCount } from './waiting-invitations'

/** A button that leads somebody who already works somewhere to their new invitations; nothing when none waits. */
export function NewInvitations({ me, className }: { me: MeOut; className?: string }) {
  const count = useWaitingInvitationsCount(me)
  if (count === 0) return null
  return (
    <Link to="/zaproszenia" className={cn(buttonLook({ variant: 'secondary', size: 'normal' }), 'text-center', className)}>
      {count === 1
        ? 'Masz nowe zaproszenie do pracy. Zobacz'
        : `Masz ${countWords(count, ['zaproszenie', 'zaproszenia', 'zaproszeń'])} do pracy. Zobacz`}
    </Link>
  )
}
