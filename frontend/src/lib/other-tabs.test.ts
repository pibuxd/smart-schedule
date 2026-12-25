import { afterEach, describe, expect, it, vi } from 'vitest'

import { announcePerson, watchPerson } from './other-tabs'

const told = (newValue: string | null, key = 'grafikomat.person') =>
  window.dispatchEvent(new StorageEvent('storage', { key, newValue }))

describe('other tabs', () => {
  afterEach(() => window.localStorage.clear())

  it('starts a tab again when somebody else logged in or the person logged out in another one', () => {
    let person: string | undefined = 'szymon'
    const reload = vi.fn()
    const stop = watchPerson(() => person, reload)

    told('szymon') // The same person opened one more tab.
    told('julia', 'grafikomat.company')
    expect(reload).not.toHaveBeenCalled()
    told('julia')
    expect(reload).toHaveBeenCalledTimes(1)
    told(null)
    expect(reload).toHaveBeenCalledTimes(2)

    // The login screen: nobody here yet, then somebody logs in in another tab.
    person = undefined
    told(null)
    expect(reload).toHaveBeenCalledTimes(2)
    told('julia')
    expect(reload).toHaveBeenCalledTimes(3)
    stop()
    told('szymon')
    expect(reload).toHaveBeenCalledTimes(3)
  })

  it('tells the other tabs who is logged in', () => {
    announcePerson('szymon')
    expect(window.localStorage.getItem('grafikomat.person')).toBe('szymon')
    announcePerson(null)
    expect(window.localStorage.getItem('grafikomat.person')).toBeNull()
  })
})
