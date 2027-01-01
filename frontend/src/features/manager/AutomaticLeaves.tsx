import { useQueryClient } from '@tanstack/react-query'

import type { AutoLeaveLocationOut } from '../../api/generated/model'
import { useUpdateLocation } from '../../api/generated/tenancy/tenancy'
import { Card } from '../../components/ui/card'
import { Section } from '../../components/ui/field'
import { InlineError } from '../../components/ui/status'
import { Switch } from '../../components/ui/switch'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'

/**
 * "Automatyczne zatwierdzanie" at the end of "Urlopy": in which of my locations a leave waits for nobody. Each location
 * has its own switch, saved at once; what still waits for the manager is decided on the server (`why_it_waits`).
 */
export function AutomaticLeaves({ locations, readOnly }: { locations: AutoLeaveLocationOut[]; readOnly: boolean }) {
  if (locations.length === 0) return null
  const several = locations.length > 1
  return (
    <Section collapsible title="Automatyczne zatwierdzanie" status={summary(locations)}>
      <div className="grid max-w-[34rem] gap-3 pb-1">
        <p className="m-0">
          Urlop zatwierdza się od razu, gdy pracownik o niego poprosi. Dostaniesz powiadomienie i możesz cofnąć zgodę.
        </p>
        <Card as="ul" kind="list" className="grid divide-y divide-grid">
          {locations.map((location) => (
            <LocationSwitch
              key={location.id}
              location={location}
              label={several ? location.name : 'Zatwierdzaj urlopy automatycznie'}
              readOnly={readOnly}
            />
          ))}
        </Card>
        <div className="grid gap-1 text-sm text-ink-muted">
          <p className="m-0">Także po włączeniu decydujesz o prośbach:</p>
          <ul className="m-0 list-disc pl-5">
            <li>wysłanych wcześniej,</li>
            <li>na dni, w które ta osoba ma już zmianę w grafiku,</li>
            <li>na dni, na które wcześniej nie było zgody.</li>
          </ul>
          <p className="m-0">
            Nie ma limitu osób na urlopie tego samego dnia.
            {several && ' Liczy się główny lokal pracownika.'}
          </p>
        </div>
      </div>
    </Section>
  )
}

function summary(locations: AutoLeaveLocationOut[]): string {
  const on = locations.filter((location) => location.leave_without_approval).length
  if (on === 0) return 'wyłączone'
  return on === locations.length ? 'włączone' : `włączone w ${on} z ${locations.length} lokali`
}

type LocationSwitchProps = { location: AutoLeaveLocationOut; label: string; readOnly: boolean }

/** The switch itself is the confirmation: it stays where it was put, or goes back with the reason under it. */
function LocationSwitch({ location, label, readOnly }: LocationSwitchProps) {
  const queryClient = useQueryClient()
  const update = useUpdateLocation({
    mutation: {
      // One after another, so switching on and off again quickly ends the way the manager left it.
      scope: { id: `automatic-leaves:${location.id}` },
      // Pending until the list is read again, so the switch does not jump back for a moment.
      onSuccess: () => queryClient.invalidateQueries(),
    },
  })
  const on = update.isPending ? update.variables.data.leave_without_approval : location.leave_without_approval
  return (
    <li className="px-3 py-1">
      <Switch
        label={label}
        checked={on ?? false}
        disabled={readOnly}
        onCheckedChange={(checked) =>
          update.mutate({ locationId: location.id, data: { leave_without_approval: checked } })
        }
      />
      {update.isError && (
        <div className="pb-2">
          <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>
        </div>
      )}
    </li>
  )
}
