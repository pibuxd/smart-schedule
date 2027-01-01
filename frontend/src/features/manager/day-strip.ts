/** One day of the schedule on the strip a phone shows (`DayStrip`), with how many shifts have no person. */
export type StripDay = { date: string; holes: number }

/** The day a phone opens the grid on: in a draft the first one with an empty shift ahead, else today, else the first. */
export function firstDay(days: StripDay[], today: string, editable: boolean): string {
  const hole = editable ? days.find((d) => d.holes > 0 && d.date >= today) : undefined
  return (hole ?? days.find((d) => d.date === today) ?? days[0])?.date ?? ''
}
