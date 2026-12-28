import { useJobHoursByMonth } from '../../api/generated/staffing/staffing'
import { TextField } from '../../components/ui/field'
import { SelectField } from '../../components/ui/select'
import { type JobSize, jobWords, numberOf, type Target } from './target-hours'

/** "Cel godzin w miesiącu": from the size of a job, counted by the server for each month, or the manager's own number. */
export function TargetFields({
  target,
  onChange,
  max,
  ignored,
}: {
  target: Target
  onChange: (target: Target) => void
  max: string
  /** The rule "Cel godzin" is off in this location. */
  ignored: boolean
}) {
  const months = useJobHoursByMonth({ query: { enabled: target.kind === 'job' } })
  const off = ignored ? 'W tym lokalu generator go nie liczy: włącz „Cel godzin” w zakładce „Zasady”.' : undefined
  const job = target.kind === 'job' ? jobWords(months.data?.data ?? [], target.size, numberOf(max)) : ''
  const hint = {
    none: 'Np. etat: godziny policzą się same na każdy miesiąc.',
    job: off ?? (job || undefined),
    own: undefined, // under the number
  }[target.kind]
  return (
    <>
      <SelectField
        label="Cel godzin w miesiącu"
        value={target.kind === 'job' ? String(target.size) : target.kind === 'own' ? 'own' : ''}
        onChange={(value) => {
          if (value === '') onChange({ kind: 'none' })
          else if (value === 'own') onChange({ kind: 'own', hours: '' })
          else onChange({ kind: 'job', size: Number(value) as JobSize })
        }}
        options={[
          { value: '', label: 'Bez celu' },
          { value: '100', label: 'Pełny etat' },
          { value: '75', label: '3/4 etatu' },
          { value: '50', label: '1/2 etatu' },
          { value: 'own', label: 'Własna liczba godzin' },
        ]}
        hint={hint}
      />
      {target.kind === 'own' && (
        <TextField
          label="Ile godzin w miesiącu"
          type="number"
          inputMode="numeric"
          min={1}
          max={400}
          required
          value={target.hours}
          onChange={(e) => onChange({ kind: 'own', hours: e.target.value })}
          hint={off}
        />
      )}
    </>
  )
}
