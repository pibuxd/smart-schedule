import { createFileRoute } from '@tanstack/react-router'

import { DeletedScreen } from '../../features/manager/DeletedScreen'

export const Route = createFileRoute('/kierownik/usuniete')({
  component: () => <DeletedScreen />,
})
