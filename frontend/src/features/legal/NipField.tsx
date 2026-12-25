import { TextField } from '../../components/ui/field'

/** The company's tax number: it says who concludes the data processing agreement. The server checks its last digit. */
export function NipField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <TextField
      label="NIP firmy"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      inputMode="numeric"
      autoComplete="off"
      placeholder="123-456-32-18"
      required
      maxLength={20}
      hint="Trafia tylko do umowy powierzenia danych."
    />
  )
}
