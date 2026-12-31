import { createFileRoute } from '@tanstack/react-router'

import { LeavesScreen } from '../../features/manager/LeavesScreen'

export const Route = createFileRoute('/kierownik/urlopy')({ component: LeavesScreen })
