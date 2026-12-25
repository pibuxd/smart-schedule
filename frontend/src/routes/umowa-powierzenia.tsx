import { createFileRoute } from '@tanstack/react-router'

import { DataAgreement } from '../features/legal/DataAgreement'

// Public, like the privacy policy: a company can read the agreement before it registers.
export const Route = createFileRoute('/umowa-powierzenia')({
  component: DataAgreement,
})
