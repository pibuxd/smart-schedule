import { useQueryClient } from '@tanstack/react-query'

import type { AutoLeaveLocationOut } from '../../api/generated/model'
import { useUpdateLocation } from '../../api/generated/tenancy/tenancy'
import { CheckField, Section } from '../../components/ui/field'
import { InlineError } from '../../components/ui/status'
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
      <p className="m-0 max-w-[70ch]">
        Urlop zatwierdza się od razu, gdy pracownik o niego poprosi. Dostaniesz powiadomienie i możesz cofnąć zgodę.
      </p>
      <div>
        {locations.map((location) => (
          <Switch
            key={location.id}
            location={location}
            label={several ? location.name : 'Zatwierdzaj urlopy automatycznie'}
            readOnly={readOnly}
          />
        ))}
      </div>
      <div className="grid max-w-[70ch] gap-1 text-sm text-ink-muted">
        <p className="m-0">Na Twoją decyzję nadal czekają prośby:</p>
        <ul className="m-0 grid gap-0.5 pl-5">
          <li>wysłane przed włączeniem,</li>
          <li>na dni, w które ta osoba ma już zmianę w grafiku,</li>
          <li>na dni, na które wcześniej nie było zgody.</li>
        </ul>
        <p className="m-0">
          Nie ma limitu osób na urlopie tego samego dnia.
          {several && ' Liczy się główny lokal pracownika.'}
        </p>
      </div>
    </Section>
  )
}

function summary(locations: AutoLeaveLocationOut[]): string {
  const on = locations.filter((location) => location.leave_without_approval).length
  if (on === 0) return 'wyłączone'
  return on === locations.length ? 'włączone' : `włączone w ${on} z ${locations.length} lokali`
}

function Switch({ location, label, readOnly }: { location: AutoLeaveLocationOut; label: string; readOnly: boolean }) {
  const queryClient = useQueryClient()
  // Pending until the list is read again, so the box does not jump back for a moment.
  const update = useUpdateLocation({ mutation: { onSuccess: () => queryClient.invalidateQueries() } })
  const on = update.isPending ? update.variables.data.leave_without_approval : location.leave_without_approval
  return (
    <div>
      <CheckField
        label={label}
        checked={on ?? false}
        disabled={readOnly || update.isPending}
        onChange={(e) =>
          update.mutate({ locationId: location.id, data: { leave_without_approval: e.target.checked } })
        }
      />
      {update.isSuccess && (
        <p role="status" className="m-0 font-semibold text-ink">
          Zapisane.
        </p>
      )}
      {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
    </div>
  )
}
