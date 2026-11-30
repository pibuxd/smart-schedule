import { createFileRoute } from '@tanstack/react-router'

import { AccountDeletionInfo } from '../features/legal/AccountDeletionInfo'

// Public: Google Play asks for a page about deleting an account that works without the app.
export const Route = createFileRoute('/usuwanie-konta')({
  component: AccountDeletionInfo,
})
