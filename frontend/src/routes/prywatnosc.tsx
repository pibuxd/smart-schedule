import { createFileRoute } from '@tanstack/react-router'

import { PrivacyPolicy } from '../features/legal/PrivacyPolicy'

// Public: the stores and the apps link here (no login needed).
export const Route = createFileRoute('/prywatnosc')({
  component: PrivacyPolicy,
})
