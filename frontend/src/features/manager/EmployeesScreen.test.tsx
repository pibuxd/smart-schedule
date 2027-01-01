import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, findSelect } from '../../test/select'
import { EmployeesScreen } from './EmployeesScreen'
import { AsManager } from './test-utils'
import { UndoProvider } from './Undo'

const person = (id: string, first: string, experience: 1 | 2 | 3) => ({
  id,
  first_name: first,
  last_name: 'Nowak',
  phone: '+48600100001',
  position_ids: ['p1'],
  experience,
  position_experience: [{ position_id: 'p1', experience }],
  max_hours_month: null,
  target_hours_month: null,
  is_active: true,
  is_manager: false,
  draft_shifts: 0,
})

const setup = { positions: [{ id: 'p1', name: 'Kelner', employees: 2 }], shift_types: [], staffing: [], exceptions: [], day_sets: [], closures: [], arranged: [], spare_staffing: [] }

describe('EmployeesScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the experience label and lets the manager change it', async () => {
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [person('e1', 'Ala', 1), person('e2', 'Ola', 3)]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'PATCH') return [200, person('e1', 'Ala', 2)]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    expect(await screen.findByText('Początkujący')).toBeInTheDocument()
    expect(screen.getByText('Doświadczony')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByRole('radio', { name: /Początkujący/ })).toBeChecked()
    fireEvent.click(within(sheet).getByRole('radio', { name: /Samodzielny/ }))
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))

    await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    const patch = calls.find((c) => c.method === 'PATCH')!
    expect(patch.url).toBe('/api/employees/e1')
    expect((patch.body as { experience: number }).experience).toBe(2)
  })

  it('says why an invitation was not cancelled, also once it is gone from the list', async () => {
    const invitation = (id: string, phone: string) => ({
      id, phone, first_name: '', last_name: '', role: 'employee', status: 'pending', position_ids: [],
    })
    let waiting = [invitation('i1', '+48601000001'), invitation('i2', '+48601000002')]
    let refusal: [number, unknown] = [500, {}]
    mockApi((method, path) => {
      if (method === 'POST') return refusal
      if (path.endsWith('/employees')) return [200, [person('e1', 'Ala', 1)]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, waiting]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    const row = (await screen.findByText('+48 601 000 001')).closest('li')!
    fireEvent.click(within(row).getByRole('button', { name: 'Anuluj zaproszenie' }))
    expect(await within(row).findByText(/To błąd po stronie Grafikomatu/)).toBeInTheDocument()

    // Accepted a moment ago: the list is read again without it.
    refusal = [409, { detail: 'To zaproszenie nie jest już aktualne.' }]
    waiting = [waiting[1]]
    fireEvent.click(within(row).getByRole('button', { name: 'Anuluj zaproszenie' }))
    await vi.waitFor(() => expect(screen.queryByText('+48 601 000 001')).not.toBeInTheDocument())
    expect(screen.getByText('To zaproszenie nie jest już aktualne.')).toBeInTheDocument()
    expect(screen.getByText('+48 601 000 002')).toBeInTheDocument()
  })

  const openAla = async (ala: object, rules = { items: [{ code: 'target_hours', enabled: true }] }) => {
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [{ ...person('e1', 'Ala', 1), ...ala }]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (path.endsWith('/scopes/location/l1/rules')) return [200, rules]
      if (path.endsWith('/job-hours')) {
        return [200, [
          { year: 2026, month: 12, full: 160, three_quarters: 120, half: 80 },
          { year: 2027, month: 1, full: 152, three_quarters: 114, half: 76 },
          { year: 2027, month: 2, full: 160, three_quarters: 120, half: 80 },
          { year: 2027, month: 3, full: 176, three_quarters: 132, half: 88 },
        ]]
      }
      if (method === 'PATCH') return [200, person('e1', 'Ala', 1)]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    await screen.findByRole('dialog')
    const save = async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Zapisz' }))
      await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
      return calls.find((c) => c.method === 'PATCH')!.body
    }
    return { save }
  }
  const IGNORED = 'W tym lokalu generator go nie liczy: włącz „Cel godzin” w zakładce „Zasady”.'

  it('says when a target does not count here', async () => {
    await openAla({ target_hours_month: 120 }, { items: [{ code: 'target_hours', enabled: false }] })
    const hours = screen.getByLabelText('Ile godzin w miesiącu')
    expect(hours).toHaveValue(120)
    await vi.waitFor(() => expect(hours).toHaveAccessibleDescription(IGNORED))
    await chooseOption('Cel godzin w miesiącu', '1/2 etatu')
    expect(await findSelect('Cel godzin w miesiącu')).toHaveAccessibleDescription(IGNORED)
    // Without a target there is nothing to count.
    await chooseOption('Cel godzin w miesiącu', 'Bez celu')
    expect(await findSelect('Cel godzin w miesiącu')).not.toHaveAccessibleDescription(IGNORED)
  })

  it('sets the target from the size of a job and shows its hours in the coming months', async () => {
    const { save } = await openAla({ target_hours_month: 120 })
    await chooseOption('Cel godzin w miesiącu', '3/4 etatu')
    expect(screen.queryByLabelText('Ile godzin w miesiącu')).not.toBeInTheDocument()
    const target = await findSelect('Cel godzin w miesiącu')
    await vi.waitFor(() =>
      expect(target).toHaveAccessibleDescription('Grudzień 120 godz., styczeń 114 godz., luty 120 godz.'),
    )
    fireEvent.change(screen.getByLabelText('Najwyżej godzin w miesiącu'), { target: { value: '116' } })
    expect(target).toHaveAccessibleDescription(
      'Grudzień 116 godz., styczeń 114 godz., luty 116 godz. Cel nie przekracza maksimum tej osoby.',
    )
    expect(await save()).toMatchObject({ target_fte: 75, target_hours_month: null, max_hours_month: 116 })
  })

  it('goes back from a job to a number of hours', async () => {
    const { save } = await openAla({ target_fte: 100, max_hours_month: 184 })
    expect(screen.getByText('cel: pełny etat, najwyżej 184 godz. w miesiącu')).toBeInTheDocument()
    expect(await findSelect('Cel godzin w miesiącu')).toHaveTextContent('Pełny etat')
    await chooseOption('Cel godzin w miesiącu', 'Własna liczba godzin')
    fireEvent.change(screen.getByLabelText('Ile godzin w miesiącu'), { target: { value: '90' } })
    const sent = await save()
    expect(sent).toMatchObject({ target_fte: null, target_hours_month: 90 })
    expect(sent).not.toHaveProperty('max_hours_month')
  })

  it('invites a number from another country', async () => {
    let waiting: unknown[] = []
    const olena = { id: 'i1', location_id: 'l1', phone: '+380501234567', first_name: 'Olena', last_name: '', role: 'employee', status: 'pending', position_ids: [], created_at: '2026-11-25T10:00:00Z', decided_at: null }
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, []]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations') && method === 'GET') return [200, waiting]
      if (path.endsWith('/invitations')) {
        waiting = [olena]
        return [201, olena]
      }
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    await chooseOption('Kraj numeru', 'Ukraina +380')
    fireEvent.change(screen.getByLabelText('Numer telefonu'), { target: { value: '50 123 4567' } })
    fireEvent.change(screen.getByLabelText('Imię (nieobowiązkowo)'), { target: { value: 'Olena' } })
    fireEvent.click(screen.getByRole('button', { name: 'Zaproś' }))

    expect(await screen.findByText(/Zaproszenie na numer \+380 501 234 567 nie przychodzi SMS-em/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Skopiuj wiadomość dla pracowników' })).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'POST')!
    expect((post.body as { phone: string }).phone).toBe('+380501234567')
    // The next person starts from Poland again.
    expect(await findSelect('Kraj numeru')).toHaveTextContent('+48')
  })

  it('lets the manager set another level on one position', async () => {
    const two = {
      ...person('e1', 'Ala', 3),
      position_ids: ['p1', 'p2'],
      position_experience: [
        { position_id: 'p1', experience: 3 },
        { position_id: 'p2', experience: 1 },
      ],
    }
    const positions = [...setup.positions, { id: 'p2', name: 'Barista', employees: 1 }]
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [two]]
      if (path.endsWith('/setup')) return [200, { ...setup, positions }]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'PATCH') return [200, two]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    expect(await screen.findByText('Barista: początkujący')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    expect(await findSelect('Stopień na stanowisku Barista')).toHaveTextContent('Początkujący')
    await chooseOption('Stopień na stanowisku Kelner', 'Samodzielny')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))

    await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    const body = calls.find((c) => c.method === 'PATCH')!.body as { position_experience: unknown }
    expect(body.position_experience).toEqual([
      { position_id: 'p1', experience: 2 },
      { position_id: 'p2', experience: 1 },
    ])
  })

  it('lets the Grafikomat team invite the owner of the company', async () => {
    const calls = mockApi((method, path) => {
      if (path === '/api/me') return [200, { id: 'u1', phone: '+48500100100', first_name: 'Piotr', last_name: '', companies: [], pending_invitations: 0, support: true }]
      if (path.endsWith('/employees')) return [200, []]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations') && method === 'GET') return [200, []]
      if (path.endsWith('/invitations'))
        return [201, { id: 'i1', location_id: 'l1', phone: '+48602300400', first_name: 'Ola', last_name: '', role: 'owner', status: 'pending', position_ids: [], created_at: '2026-12-14T10:00:00Z', decided_at: null }]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager support>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '602 300 400' } })
    fireEvent.click(screen.getByRole('checkbox', { name: /Jako kierownika/ }))
    // Owner and manager exclude each other.
    fireEvent.click(screen.getByRole('checkbox', { name: /Jako właściciela firmy/ }))
    expect(screen.getByRole('checkbox', { name: /Jako kierownika/ })).not.toBeChecked()
    fireEvent.click(screen.getByRole('button', { name: 'Zaproś' }))

    await vi.waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
    expect((calls.find((c) => c.method === 'POST')!.body as { role: string }).role).toBe('owner')
    // The next person is not invited as an owner by a box left ticked.
    await vi.waitFor(() => expect(screen.getByRole('checkbox', { name: /Jako właściciela firmy/ })).not.toBeChecked())
    // The team does not work shifts, so it is not offered to add itself.
    expect(screen.queryByRole('button', { name: 'Dodaj mnie jako pracownika' })).not.toBeInTheDocument()
  })

  it('offers the owner choice only to the Grafikomat team', async () => {
    mockApi((_method, path) => {
      if (path.endsWith('/employees')) return [200, []]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    expect(await screen.findByRole('checkbox', { name: /Jako kierownika/ })).toBeInTheDocument()
    expect(screen.queryByRole('checkbox', { name: /Jako właściciela firmy/ })).not.toBeInTheDocument()
  })

  it('lets a manager who also works shifts add themselves with one button', async () => {
    let added = false
    const me = { ...person('e9', 'Teresa', 2), phone: '+48500100100', is_manager: true }
    const calls = mockApi((method, path) => {
      if (path === '/api/me') return [200, { id: 'u1', phone: '+48500100100', first_name: 'Teresa', last_name: 'Nowak', companies: [], pending_invitations: 0 }]
      if (method === 'POST' && path.endsWith('/employees/me')) {
        added = true
        return [200, me]
      }
      if (path.endsWith('/employees')) return [200, added ? [person('e1', 'Ala', 1), me] : [person('e1', 'Ala', 1)]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Dodaj mnie jako pracownika' }))
    await vi.waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/locations/l1/employees/me')).toBe(true))
    expect(await screen.findByText('Teresa Nowak')).toBeInTheDocument()
    await vi.waitFor(() => expect(screen.queryByRole('button', { name: 'Dodaj mnie jako pracownika' })).not.toBeInTheDocument())
  })

  describe('managers of the location', () => {
    const beata = { id: 'm1', first_name: 'Beata', last_name: 'Lis', phone: '+48602300500', employee_id: null, also_manages: [], also_works_in: [] }
    const alaRuns = { ...beata, id: 'm2', first_name: 'Ala', last_name: 'Nowak', employee_id: 'e1', also_works_in: ['Rynek'] }

    function show(managers: unknown[], people: unknown[], role: 'owner' | 'manager' = 'owner') {
      const calls = mockApi((method, path) => {
        if (method === 'POST') return [201, alaRuns]
        if (method === 'DELETE') return [204, null]
        if (path.endsWith('/managers')) return [200, managers]
        if (path.endsWith('/employees')) return [200, people]
        if (path.endsWith('/setup')) return [200, setup]
        if (path.endsWith('/invitations')) return [200, []]
        return [404, { detail: 'Nie ma' }]
      })
      renderScreen(
        <AsManager role={role}>
          <EmployeesScreen locationId="l1" />
        </AsManager>,
      )
      return calls
    }
    const open = async (name: string) => {
      fireEvent.click(await screen.findByRole('button', { name: `Zmień: ${name}` }))
      return screen.findByRole('dialog')
    }

    it('makes an employee a manager after asking once more', async () => {
      const calls = show([], [person('e1', 'Ala', 1)])
      const sheet = await open('Ala Nowak')
      fireEvent.click(await within(sheet).findByRole('button', { name: 'Zrób kierownikiem tego lokalu' }))
      expect(calls.some((c) => c.method === 'POST')).toBe(false)
      fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, zrób kierownikiem' }))
      await vi.waitFor(() =>
        expect(calls.find((c) => c.method === 'POST')).toMatchObject({
          url: '/api/locations/l1/managers',
          body: { employee_id: 'e1' },
        }),
      )
    })

    it('does not offer it for the owner, an invited person or a manager of this location', async () => {
      const owner = { ...person('e2', 'Ola', 1), is_manager: true, is_owner: true }
      const invited = { ...person('e3', 'Ewa', 1), invited: true, invitation_id: 'i1' }
      show([alaRuns], [{ ...person('e1', 'Ala', 1), is_manager: true }, owner, invited])
      expect(await screen.findByText('Kierownicy (1)')).toBeInTheDocument()
      for (const name of ['Ala Nowak', 'Ola Nowak', 'Ewa Nowak']) {
        const sheet = await open(name)
        expect(within(sheet).queryByRole('button', { name: 'Zrób kierownikiem tego lokalu' })).not.toBeInTheDocument()
        fireEvent.keyDown(sheet, { key: 'Escape' })
        await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      }
    })

    it('says who loses access, and takes only the role from somebody who works shifts', async () => {
      const calls = show([alaRuns, beata], [{ ...person('e1', 'Ala', 1), is_manager: true }])
      // Beata works no shifts, so there is only one thing to do with her role.
      fireEvent.click(await screen.findByRole('button', { name: 'Usuń z lokalu: Beata Lis' }))
      expect(await screen.findByText(/Straci dostęp do firmy/)).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Odbierz rolę kierownika: Beata Lis' })).not.toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Zostaw' }))

      fireEvent.click(await screen.findByRole('button', { name: 'Odbierz rolę kierownika: Ala Nowak' }))
      expect(await screen.findByText(/Zostanie pracownikiem tutaj i w: Rynek\./)).toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Tak, odbierz rolę' }))
      await vi.waitFor(() =>
        expect(calls.find((c) => c.method === 'DELETE')?.url).toBe('/api/locations/l1/managers/m2?leave=false'),
      )
    })

    it('says how many shifts a manager leaves behind, when they leave and not when only the role goes', async () => {
      const ala = { ...person('e1', 'Ala', 1), is_manager: true, published_shifts: 2, draft_shifts: 5 }
      show([{ ...alaRuns, also_works_in: [] }], [ala])
      fireEvent.click(await screen.findByRole('button', { name: 'Odbierz rolę kierownika: Ala Nowak' }))
      expect(await screen.findByText(/Zostanie w nim pracownikiem/)).toBeInTheDocument()
      expect(screen.queryByText(/w opublikowanym grafiku/)).not.toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Zostaw' }))

      fireEvent.click(await screen.findByRole('button', { name: 'Usuń z lokalu: Ala Nowak' }))
      expect(await screen.findByText(/ma jeszcze 2 zmiany w opublikowanym grafiku/)).toBeInTheDocument()
      expect(screen.getByText(/ma 5 zmian w szkicu grafiku/)).toBeInTheDocument()
    })

    it('removes a manager from the people list together with the role', async () => {
      const calls = show([{ ...alaRuns, also_works_in: [] }], [{ ...person('e1', 'Ala', 1), is_manager: true, published_shifts: 2 }])
      const sheet = await open('Ala Nowak')
      await vi.waitFor(() => expect(within(sheet).getByRole('button', { name: 'Usuń z lokalu' })).toBeEnabled())
      fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń z lokalu' }))
      expect(within(sheet).getByText(/staną się wolne/)).toBeInTheDocument()
      expect(within(sheet).getByText(/ma jeszcze 2 zmiany w opublikowanym grafiku/)).toBeInTheDocument()
      fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń z lokalu' }))
      await vi.waitFor(() =>
        expect(calls.find((c) => c.method === 'DELETE')?.url).toBe('/api/locations/l1/managers/m2?leave=true'),
      )
    })

    it('does not let a manager remove another manager or the owner, or switch them off', async () => {
      const boss = { ...person('e1', 'Ala', 1), is_manager: true, can_remove: false }
      show([], [boss, person('e2', 'Ola', 1)], 'manager')
      const sheet = await open('Ala Nowak')
      expect(
        within(sheet).getByText('Tylko właściciel firmy może tę osobę wyłączyć z grafiku albo usunąć z lokalu.'),
      ).toBeInTheDocument()
      expect(within(sheet).queryByRole('checkbox', { name: /W grafiku/ })).not.toBeInTheDocument()
      expect(within(sheet).queryByRole('button', { name: 'Usuń z lokalu' })).not.toBeInTheDocument()
      expect(within(sheet).getByRole('button', { name: 'Zapisz' })).toBeEnabled()
      fireEvent.keyDown(sheet, { key: 'Escape' })
      await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      const plain = await open('Ola Nowak')
      expect(within(plain).getByRole('button', { name: 'Usuń z lokalu' })).toBeEnabled()
      expect(within(plain).getByRole('checkbox', { name: /W grafiku/ })).toBeChecked()
    })

    it('is not there for a manager', async () => {
      const calls = show([], [person('e1', 'Ala', 1)], 'manager')
      const sheet = await open('Ala Nowak')
      expect(screen.queryByText(/^Kierownicy/)).not.toBeInTheDocument()
      expect(within(sheet).queryByRole('button', { name: 'Zrób kierownikiem tego lokalu' })).not.toBeInTheDocument()
      expect(within(sheet).getByRole('button', { name: 'Usuń z lokalu' })).toBeEnabled()
      expect(calls.some((c) => c.url.endsWith('/managers'))).toBe(false)
    })
  })

  describe('someone who has not accepted the invitation yet', () => {
    const invitation = (id: string, phone: string, role = 'employee') => ({
      id, phone, first_name: 'Ewa', last_name: 'Lis', role, status: 'pending', position_ids: [],
    })
    const invited = { ...person('e1', 'Ewa', 2), phone: '+48602300400', invited: true, invitation_id: 'i1', can_change_phone: true }

    function show(people: unknown[], invitations: unknown[], as: { role?: 'owner' | 'manager'; support?: boolean } = {}) {
      const calls = mockApi((method, path) => {
        if (method === 'PATCH') return [200, people[0]]
        if (method === 'DELETE') return [204, null]
        if (path.endsWith('/employees')) return [200, people]
        if (path.endsWith('/setup')) return [200, setup]
        if (path.endsWith('/invitations')) return [200, invitations]
        return [404, { detail: 'Nie ma' }]
      })
      renderScreen(
        <AsManager {...as}>
          <EmployeesScreen locationId="l1" />
        </AsManager>,
      )
      return calls
    }

    it('is on the list with a tag; only invited managers wait below', async () => {
      show([invited, person('e2', 'Ola', 3)], [invitation('i1', '+48602300400'), invitation('i2', '+48602300401', 'manager')])

      const row = (await screen.findByText('Ewa Nowak')).closest('li')!
      expect(within(row).getByText('Zaproszenie czeka')).toBeInTheDocument()
      expect(within(screen.getByText('Ola Nowak').closest('li')!).queryByText('Zaproszenie czeka')).not.toBeInTheDocument()
      expect(await screen.findByText('Czekają na odpowiedź (1)')).toBeInTheDocument()
      expect(screen.getByText('+48 602 300 401')).toBeInTheDocument()
      expect(screen.getAllByText('+48 602 300 400')).toHaveLength(1)
    })

    it('can be edited, the phone number too', async () => {
      const calls = show([invited], [invitation('i1', '+48602300400')])

      fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ewa Nowak' }))
      const sheet = await screen.findByRole('dialog')
      expect(sheet).toHaveTextContent('Ta osoba nie przyjęła jeszcze zaproszenia.')
      const phone = within(sheet).getByLabelText('Numer telefonu')
      expect(phone).toHaveValue('602 300 400')
      fireEvent.change(phone, { target: { value: '602 300 499' } })
      fireEvent.change(within(sheet).getByLabelText('Najwyżej godzin w miesiącu'), { target: { value: '120' } })
      fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))

      await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
      expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({
        location_id: 'l1', phone: '+48602300499', max_hours_month: 120,
      })
    })

    it('is not sent a number that stayed the same', async () => {
      const calls = show([{ ...invited, phone: '+380501234567' }], [])

      fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ewa Nowak' }))
      const sheet = await screen.findByRole('dialog')
      expect(within(sheet).getByRole('combobox', { name: 'Kraj numeru' })).toHaveTextContent('+380')
      fireEvent.change(within(sheet).getByLabelText('Imię'), { target: { value: 'Olena' } })
      fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))

      await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
      expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({ location_id: 'l1', first_name: 'Olena' })
    })

    it('goes from the list when the manager cancels the invitation', async () => {
      const calls = show([invited], [invitation('i1', '+48602300400')])

      fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ewa Nowak' }))
      const sheet = await screen.findByRole('dialog')
      fireEvent.click(within(sheet).getByRole('button', { name: 'Anuluj zaproszenie' }))
      const question = within(sheet).getByText('Anulować zaproszenie: Ewa Nowak?').closest('div')!
      expect(question).toHaveTextContent('Zniknie z listy razem z tym, co dla niej ustawiono.')
      expect(question).not.toHaveTextContent('straci dostęp')
      fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, anuluj zaproszenie' }))

      await vi.waitFor(() => expect(calls.find((c) => c.method === 'DELETE')?.url).toBe('/api/employees/e1?location_id=l1'))
    })

    it('from another location keeps the number, which is their login', async () => {
      show([{ ...invited, invited: false, is_home: false, home_location_name: 'Rynek' }], [])

      fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ewa Nowak' }))
      const sheet = await screen.findByRole('dialog')
      expect(sheet).toHaveTextContent('nie odpowiedziała na zaproszenie do tego lokalu')
      expect(within(sheet).queryByLabelText('Numer telefonu')).not.toBeInTheDocument()
      expect(within(sheet).getByRole('button', { name: 'Usuń z lokalu' })).toBeInTheDocument()
    })

    it('who worked here before keeps the number, which is their login', async () => {
      show([{ ...invited, can_change_phone: false }], [])

      fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ewa Nowak' }))
      const sheet = await screen.findByRole('dialog')
      expect(within(sheet).queryByLabelText('Numer telefonu')).not.toBeInTheDocument()
      expect(sheet).toHaveTextContent('Numer +48 602 300 400 służy do logowania, więc zmienia go tylko administrator Grafikomatu.')
    })

    it.each<[string, { role: 'owner' | 'manager'; support?: boolean }, string[]]>([
      ['a manager', { role: 'manager' }, []],
      ['the owner', { role: 'owner' }, ['kierownik']],
      ['the Grafikomat team', { role: 'owner', support: true }, ['kierownik', 'właściciel']],
    ])('invited as a manager or an owner: %s cancels only what they may send', async (_who, as, cancels) => {
      show([], [invitation('i1', '+48602300401', 'manager'), invitation('i2', '+48602300402', 'owner')], as)

      await screen.findByText('Czekają na odpowiedź (2)')
      for (const role of ['kierownik', 'właściciel']) {
        const row = screen.getByText(new RegExp(`\\(${role}\\)`)).closest('li')!
        const button = within(row).queryByRole('button', { name: 'Anuluj zaproszenie' })
        if (cancels.includes(role)) expect(button).toBeEnabled()
        else expect(button).not.toBeInTheDocument()
      }
    })

    it('can be set up right after inviting, or cancelled', async () => {
      let people: unknown[] = []
      mockApi((method, path) => {
        if (method === 'DELETE') {
          people = []
          return [204, null]
        }
        if (method === 'POST') {
          people = [invited]
          return [201, invitation('i1', '+48602300400')]
        }
        if (path.endsWith('/employees')) return [200, people]
        if (path.endsWith('/setup')) return [200, setup]
        if (path.endsWith('/invitations')) return [200, people.length ? [invitation('i1', '+48602300400')] : []]
        return [404, { detail: 'Nie ma' }]
      })
      renderScreen(
        <AsManager>
          <EmployeesScreen locationId="l1" />
        </AsManager>,
      )
      fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '602 300 400' } })
      fireEvent.click(screen.getByRole('button', { name: 'Zaproś' }))

      fireEvent.click(await screen.findByRole('button', { name: 'Ustaw stanowiska i godziny' }))
      const sheet = await screen.findByRole('dialog')
      expect(sheet).toHaveTextContent('Ewa Nowak')

      fireEvent.click(within(sheet).getByRole('button', { name: 'Anuluj zaproszenie' }))
      fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, anuluj zaproszenie' }))
      await vi.waitFor(() => expect(screen.queryByText(/Zaproszenie na numer/)).not.toBeInTheDocument())
    })
  })

  it('removes a person from the location after asking once more', async () => {
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [{ ...person('e1', 'Ala', 2), draft_shifts: 3, published_shifts: 2 }]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'DELETE') return [204, null]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń z lokalu' }))
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    const question = within(sheet).getByRole('alert')
    expect(question).toHaveTextContent('Usunąć z lokalu: Ala Nowak?')
    expect(question).toHaveTextContent('Ta osoba ma 3 zmiany w szkicu grafiku.')
    expect(question).toHaveTextContent('Ta osoba ma jeszcze 2 zmiany w opublikowanym grafiku.')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń z lokalu' }))

    await vi.waitFor(() => expect(calls.find((c) => c.method === 'DELETE')?.url).toBe('/api/employees/e1?location_id=l1'))
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('offers "Cofnij" after removing a person and after cancelling an invitation', async () => {
    const waiting = { id: 'i1', phone: '+48601000001', first_name: '', last_name: '', role: 'employee', status: 'pending', position_ids: [] }
    const calls = mockApi((method, path) => {
      if (method === 'DELETE') return [200, { deletion_id: 'd-person' }]
      if (method === 'POST' && path === '/api/invitations/i1/cancel') return [200, { ...waiting, status: 'cancelled', deletion_id: 'd-invited' }]
      if (method === 'POST' && path.endsWith('/restore')) return [200, { deletion: {}, notes: [] }]
      if (path.endsWith('/employees')) return [200, [person('e1', 'Ala', 2)]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, [waiting]]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <UndoProvider>
          <EmployeesScreen locationId="l1" />
        </UndoProvider>
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń z lokalu' }))
    const question = within(sheet).getByRole('alert')
    expect(question).toHaveTextContent('Przez 24 godziny możesz to przywrócić w „Usunięte”.')
    expect(question).not.toHaveTextContent('tylko przez nowe zaproszenie')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń z lokalu' }))
    expect(await screen.findByText('Usunięto osobę z lokalu.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    await vi.waitFor(() => expect(calls.some((c) => c.url === '/api/deletions/d-person/restore')).toBe(true))

    const row = (await screen.findByText('+48 601 000 001')).closest('li')!
    fireEvent.click(within(row).getByRole('button', { name: 'Anuluj zaproszenie' }))
    expect(await screen.findByText('Anulowano zaproszenie.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    await vi.waitFor(() => expect(calls.some((c) => c.url === '/api/deletions/d-invited/restore')).toBe(true))
  })

  it('says where a person who works in several locations stays after removal from this one', async () => {
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) {
        return [200, [{ ...person('e1', 'Ala', 2), draft_shifts: 3, other_location_names: ['Rynek'] }]]
      }
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'DELETE') return [204, null]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń z lokalu' }))
    const question = within(sheet).getByRole('alert')
    expect(question).toHaveTextContent('Przestanie pracować w tym lokalu i zostanie w: Rynek.')
    expect(question).not.toHaveTextContent('w szkicu grafiku')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń z lokalu' }))
    await vi.waitFor(() => expect(calls.find((c) => c.method === 'DELETE')?.url).toBe('/api/employees/e1?location_id=l1'))
  })

  it('corrects the name, and warns about shifts in the draft before switching someone off', async () => {
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [{ ...person('e1', 'Ala', 2), draft_shifts: 8, revision: 'initial' }]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'PATCH') return [200, person('e1', 'Alicja', 2)]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.change(within(sheet).getByLabelText('Imię'), { target: { value: 'Alicja' } })
    fireEvent.click(within(sheet).getByRole('checkbox', { name: /W grafiku/ }))
    expect(within(sheet).getByRole('alert')).toHaveTextContent('Ta osoba ma 8 zmian w szkicu grafiku.')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))

    await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    const body = calls.find((c) => c.method === 'PATCH')!.body as Record<string, unknown>
    expect(body).toEqual({ first_name: 'Alicja', is_active: false, revision: 'initial', location_id: 'l1' })
    expect(body).not.toHaveProperty('phone') // the login number is changed only by the superadmin
  })

  it('shows the main location of someone from another location and does not offer switching them off', async () => {
    const guest = { ...person('e3', 'Kasia', 2), is_home: false, home_location_name: 'Rynek' }
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [guest]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'PATCH') return [200, guest]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    expect(await screen.findByText('Lokal główny: Rynek')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Zmień: Kasia Nowak' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).queryByRole('checkbox', { name: /W grafiku/ })).not.toBeInTheDocument()
    expect(within(sheet).getByText(/ustawia kierownik lokalu głównego/)).toBeInTheDocument()
    expect(within(sheet).queryByRole('radio', { name: /Doświadczony/ })).not.toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('checkbox', { name: 'Kelner' }))
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))

    await vi.waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    const body = calls.find((c) => c.method === 'PATCH')!.body as Record<string, unknown>
    expect(body).toEqual({ revision: undefined, location_id: 'l1', position_ids: [] })
  })

  it('shows the bank account number for pay and sends only a changed one', async () => {
    const ala = { ...person('e1', 'Ala', 2), bank_account: 'PL61 1090 1014 0000 0712 1981 2874', revision: 'r1' }
    const calls = mockApi((method, path) => {
      if (path.endsWith('/employees')) return [200, [ala]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      if (method === 'PATCH') return [400, { detail: 'Numer konta może mieć najwyżej 100 znaków.' }]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    const field = within(sheet).getByLabelText('Numer konta do wypłaty')
    expect(field).toHaveValue('PL61 1090 1014 0000 0712 1981 2874')
    // Extra spaces are not a change.
    fireEvent.change(field, { target: { value: 'PL61 1090 1014 0000 0712 1981  2874 ' } })
    fireEvent.change(within(sheet).getByLabelText('Najwyżej godzin w miesiącu'), { target: { value: '160' } })
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))
    await vi.waitFor(() => expect(calls.filter((c) => c.method === 'PATCH')).toHaveLength(1))
    expect(calls.find((c) => c.method === 'PATCH')!.body).not.toHaveProperty('bank_account')

    fireEvent.change(field, { target: { value: 'UA21 3223 1300 0002 6007 2335 6600 1' } })
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz' }))
    await vi.waitFor(() => expect(calls.filter((c) => c.method === 'PATCH')).toHaveLength(2))
    expect(calls.filter((c) => c.method === 'PATCH')[1].body).toMatchObject({ bank_account: 'UA21 3223 1300 0002 6007 2335 6600 1' })
    expect(await within(sheet).findByText('Numer konta może mieć najwyżej 100 znaków.')).toBeInTheDocument()
  })

  it('says up front when only the person changes their name and account (another company)', async () => {
    const ala = { ...person('e1', 'Ala', 2), other_company: true }
    mockApi((_method, path) => {
      if (path.endsWith('/employees')) return [200, [ala]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByLabelText('Numer konta do wypłaty')).toBeDisabled()
    expect(within(sheet).getByLabelText('Imię')).toBeDisabled()
    expect(
      within(sheet).getByText('Ta osoba ma konto także w innej firmie, więc imię i numer konta zmienia tylko ona sama w „Twoje dane”.'),
    ).toBeInTheDocument()
    expect(within(sheet).getByLabelText('Najwyżej godzin w miesiącu')).toBeEnabled()
  })
  it.each([
    [
      { is_manager: true },
      'Imię i numer konta kierownika albo właściciela zmienia tylko ta osoba albo właściciel firmy.',
    ],
    [
      { is_home: false, home_location_name: 'Rynek' },
      'Imię i numer konta zmienia ta osoba albo kierownik jej lokalu głównego (Rynek).',
    ],
    [
      { invitation_id: 'i1' },
      'Ta osoba nie przyjęła jeszcze zaproszenia, więc imię i numer konta zmienia tylko ona sama.',
    ],
  ])('says who changes the name and account when this manager does not (%o)', async (who, reason) => {
    const ala = { ...person('e1', 'Ala', 2), ...who, bank_account: 'PL61 1090', can_change_account: false }
    mockApi((_method, path) => {
      if (path.endsWith('/employees')) return [200, [ala]]
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/invitations')) return [200, []]
      return [404, { detail: 'Nie ma' }]
    })
    renderScreen(
      <AsManager role="manager">
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień: Ala Nowak' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByLabelText('Numer konta do wypłaty')).toHaveValue('PL61 1090')
    expect(within(sheet).getByLabelText('Numer konta do wypłaty')).toBeDisabled()
    expect(within(sheet).getByLabelText('Nazwisko')).toBeDisabled()
    expect(within(sheet).getByText(reason)).toBeInTheDocument()
  })
})
