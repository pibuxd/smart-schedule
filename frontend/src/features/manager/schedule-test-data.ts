// The schedule the tests of "Grafik" look at: three shifts on two days, the last one without a person.

export const period = {
  id: 'p1',
  location_id: 'l1',
  start: '2026-12-01',
  end: '2026-12-02',
  status: 'draft',
  deadline: '2026-11-24',
  availability_requested_at: null,
  published_version_id: null,
  latest_version_id: 'v1',
  latest_version_status: 'draft',
  active_run_id: null,
  manual_changes: 0,
  experienced_short: [],
  missing_availability: 0,
}

export const scores = {
  holes: 1,
  slots: 3,
  manager_rules: 91.25,
  employee_requests: 88,
  stability_changes: 0,
  hard_violations: 0,
  unmeasured_rules: 1,
  unscored_requests: 2,
  is_complete: false,
  is_valid: true,
  notes: [],
}

export function shift(id: string, date: string, employee: [string, string] | null, extra = {}) {
  return {
    id,
    date,
    start_time: '06:00',
    end_time: '14:00',
    hours: 8,
    shift_type_id: 'st1',
    shift_type_name: 'Ranna',
    position_id: 'pos1',
    position_name: 'Sprzedawca',
    employee_id: employee?.[0] ?? null,
    employee_name: employee?.[1] ?? '',
    pinned: false,
    manual: false,
    borrowed: false,
    wish: employee ? 'neutral' : null,
    problems: [],
    past: false,
    forced: false,
    overridden: [],
    ...extra,
  }
}

export const version = {
  id: 'v1',
  number: 1,
  status: 'draft',
  created_at: '2026-11-25T10:00:00+01:00',
  published_at: null,
  editable: true,
  period,
  location_id: 'l1',
  location_name: 'Wieliczka – Rynek',
  scores,
  shifts: [
    shift('s1', '2026-12-01', ['e1', 'Anna Wróbel'], { pinned: true }),
    shift('s2', '2026-12-01', ['e2', 'Marek Zając'], { wish: 'neutral', manual: true }),
    shift('s3', '2026-12-02', null),
  ],
  employees: [
    { id: 'e1', name: 'Anna Wróbel', position_ids: ['pos1'], hours: 8, shifts: 1, hours_total: 8, hours_missing: 92, target_hours: 100, max_hours: 120, active: true },
    { id: 'e2', name: 'Marek Zając', position_ids: ['pos1'], hours: 8, shifts: 1, hours_total: 8, hours_missing: 0, target_hours: null, max_hours: null, active: true },
  ],
  positions: [{ id: 'pos1', name: 'Sprzedawca' }],
  hard_problems: [],
  accepted_problems: [],
  rules: [
    { code: 'max_consecutive_days', label: 'Dni pracy z rzędu', hard: false, percent: 100, broken: 0, examples: [] },
    { code: 'fair_closings', label: 'Równy podział zamknięć', hard: false, percent: null, broken: 0, examples: [] },
  ],
  unmet_requests: [
    { employee_name: 'Marek Zając', text: 'Prosi o wolne 1 grudnia.', kind: 'text', percent_kept: 0 },
    { employee_name: 'Anna Wróbel', text: 'Nie chcę zamykać w piątki.', kind: 'unscored', percent_kept: null },
  ],
  unmet_request_count: 1,
  notes: ['Grafik ułożony w 12 s.'],
  changed_people: [] as string[],
  not_joined: [] as string[],
  restorable: false,
  today: '2026-11-26',
  history: [
    { id: 'v1', number: 1, status: 'draft', created_at: '2026-11-25T10:00:00+01:00', published_at: null, generated: true, created_by_name: 'Teresa Gawlik' },
  ],
}

export const explanation = {
  shift: shift('s3', '2026-12-02', null),
  summary: 'Tę zmianę może wziąć 1 osoba, ale jest potrzebna gdzie indziej.',
  candidates: [
    {
      employee_id: 'e1',
      name: 'Anna Wróbel',
      current: false,
      possible: true,
      can_force: false,
      problems: [],
      clash: false,
      notes: [],
      wish: 'prefer',
      hours: 16,
      target_hours: 100,
      max_hours: 120,
      holes: 0,
      manager_rules: 92,
      employee_requests: 90,
    },
    {
      employee_id: 'e2',
      name: 'Marek Zając',
      current: false,
      possible: false,
      can_force: true,
      problems: ['Marek Zając ma zaznaczone „nie mogę” (02.12 Ranna 06:00–14:00).'],
      clash: false,
      notes: [],
      wish: 'cannot',
      hours: 16,
      target_hours: null,
      max_hours: null,
      holes: 0,
      manager_rules: 91,
      employee_requests: 80,
    },
  ],
  history: [
    { at: '2026-11-20T10:00:00+01:00', reason: 'offer', from_name: 'Ola Kos', to_name: '', by_name: 'Piotr' },
  ],
}

export const fine = { ok: true, problems: [], warnings: [], before: scores, after: scores, clashes: [], problems_if_removed: [], ok_if_removed: true }

/** "Grafik" opens in the view "Tabela", as for somebody who chose it before. */
export const openInTable = () => window.localStorage.setItem('grafikomat.widok-grafiku', 'table')
