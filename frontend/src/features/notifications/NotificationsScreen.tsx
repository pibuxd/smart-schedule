import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronRight, X } from 'lucide-react'
import { useEffect } from 'react'

import type { NotificationOut, NotificationsOut } from '../../api/generated/model'
import {
  getMyNotificationsQueryKey,
  useDismissAllNotifications,
  useDismissNotification,
  useMarkNotificationsRead,
  useMyNotifications,
} from '../../api/generated/notifications/notifications'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { NOTIFICATIONS_REFRESH_MS, whenText } from './unread'

const LINKS = {
  schedule: { to: '/grafik', label: 'Zobacz „Mój grafik”' },
  availability: { to: '/kiedy-moge', label: 'Zaznacz, kiedy możesz' },
  offers: { to: '/kierownik/oddane-zmiany', label: 'Otwórz „Oddane zmiany”' },
  leaves: { to: '/kierownik/urlopy', label: 'Otwórz „Urlopy”' },
  hours: { to: '/kierownik/godziny', label: 'Otwórz „Godziny”' },
  changes: { to: '/kierownik/historia', label: 'Otwórz „Historia zmian”' },
} as const

/** The manager has marked the days or decided about leave: there is something to look at, nothing to mark. */
const SEE_AVAILABILITY = new Set(['availability_set', 'leave_approved', 'leave_rejected'])

/** In-app notifications, newest first. Opening the screen marks them as seen; new ones stay highlighted once. */
export function NotificationsScreen({
  companyId,
  now = new Date(),
  forManager = false,
}: {
  companyId: string
  now?: Date
  forManager?: boolean
}) {
  const notifications = useMyNotifications({ company_id: companyId }, { query: { refetchInterval: NOTIFICATIONS_REFRESH_MS } })
  const markRead = useMarkNotificationsRead()
  const dismiss = useDismissNotification()
  const dismissAll = useDismissAllNotifications()
  const queryClient = useQueryClient()
  const data = notifications.data?.status === 200 ? (notifications.data.data as NotificationsOut) : undefined
  const unseen = data?.notifications.filter((n) => !n.read).map((n) => n.id) ?? []
  const unseenKey = unseen.join(',')

  const key = getMyNotificationsQueryKey({ company_id: companyId })
  /** Take notifications off the list at once; the server confirms in the background. */
  const drop = (gone: (n: NotificationOut) => boolean) =>
    queryClient.setQueryData(key, (old: typeof notifications.data) =>
      old?.status === 200
        ? {
            ...old,
            data: {
              notifications: old.data.notifications.filter((n) => !gone(n)),
              unread: old.data.notifications.filter((n) => !n.read && !gone(n)).length,
            },
          }
        : old,
    )
  const refresh = () => void queryClient.invalidateQueries({ queryKey: key })

  useEffect(() => {
    if (!unseenKey) return
    markRead.mutate(
      { data: { company_id: companyId, ids: unseenKey.split(',') } },
      {
        // The badge drops to zero now; the list keeps "Nowe" on what was new until the next refresh.
        onSuccess: () =>
          queryClient.setQueryData(key, (old: typeof notifications.data) =>
            old?.status === 200 ? { ...old, data: { ...old.data, unread: 0 } } : old,
          ),
      },
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per set of unseen notifications
  }, [companyId, unseenKey])

  if (notifications.isPending) return <Loading>Wczytuję powiadomienia…</Loading>
  if (failedToRead(notifications) || !data) {
    return (
      <ErrorState onRetry={() => void notifications.refetch()}>
        {errorMessage(notifications.error, 'Nie udało się wczytać powiadomień. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  if (data.notifications.length === 0) {
    return (
      <EmptyState title="Nie masz powiadomień">
        <p className="m-0">
          {forManager
            ? 'Damy Ci tu znać, gdy ktoś odda zmianę albo zgłosi się, żeby ją wziąć.'
            : 'Damy Ci tu znać, gdy kierownik poprosi o dyspozycje, pokaże nowy grafik albo ktoś odda zmianę, którą możesz wziąć.'}
        </p>
      </EmptyState>
    )
  }
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center justify-end gap-3">
        {(dismiss.isError || dismissAll.isError) && (
          <InlineError>{errorMessage(dismiss.error ?? dismissAll.error, NETWORK_PROBLEM)}</InlineError>
        )}
        <Button
          variant="quiet"
          size="normal"
          disabled={dismissAll.isPending}
          onClick={() =>
            dismissAll.mutate(
              { params: { company_id: companyId } },
              { onSuccess: () => drop(() => true), onError: refresh },
            )
          }
        >
          Usuń wszystkie
        </Button>
      </div>
      <ul className="m-0 grid list-none gap-3 p-0">
        {data.notifications.map((notification) => (
          <NotificationItem
            key={notification.id}
            notification={notification}
            now={now}
            onDismiss={() => {
              drop((n) => n.id === notification.id)
              dismiss.mutate({ notificationId: notification.id }, { onError: refresh })
            }}
          />
        ))}
      </ul>
    </div>
  )
}

function NotificationItem({
  notification,
  now,
  onDismiss,
}: {
  notification: NotificationOut
  now: Date
  onDismiss: () => void
}) {
  const link = notification.link === 'none' ? null : LINKS[notification.link]
  const label = SEE_AVAILABILITY.has(notification.kind) ? 'Zobacz „Kiedy mogę”' : link?.label
  return (
    // A card with a link opens with a tap anywhere on it (the link's area covers the card): people tap the message.
    <li
      className={
        'relative grid gap-2 rounded-lg border bg-surface p-4 ' +
        (link ? 'hover:bg-accent-soft/40 ' : '') +
        (notification.read ? 'border-line' : 'border-line border-l-8 border-l-accent')
      }
    >
      <div className="flex items-start justify-between gap-3">
        <div className="grid gap-2">
          <div className="flex items-baseline gap-3 text-sm text-ink-muted">
            <span>{whenText(new Date(notification.created_at), now)}</span>
            {/* Black, not blue: blue is what can be tapped. */}
            {!notification.read && <b className="text-ink">Nowe</b>}
          </div>
          <p className="m-0 text-base">{notification.text}</p>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Usuń powiadomienie"
          title="Usuń powiadomienie"
          className="relative z-10 -mt-2 -mr-2 inline-flex min-h-(--touch) min-w-(--touch) shrink-0 cursor-pointer items-center justify-center rounded-md text-ink-muted hover:bg-accent-soft hover:text-ink"
        >
          <X aria-hidden="true" size={22} />
        </button>
      </div>
      {link && (
        <Link
          to={link.to}
          // A request for availability (or the manager's change of it) opens "Kiedy mogę" on its month, not on today's.
          search={notification.link === 'availability' && notification.month ? { miesiac: notification.month } : {}}
          // It does not sink while pressed: a moved box would pull the area in from the card and lose the tap.
          className={cn(
            buttonLook({ variant: 'quiet', size: 'normal' }),
            'justify-self-start after:absolute after:inset-0 active:translate-none',
          )}
        >
          {label}
          <ChevronRight aria-hidden="true" size={20} />
        </Link>
      )}
    </li>
  )
}
