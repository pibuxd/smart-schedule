import type { LocationOut } from '../../api/generated/model'
import { useLocationDetail } from '../../api/generated/tenancy/tenancy'
import { usePageTitle } from '../../lib/page-title'

/** The browser tab of one screen of a location, the location first: "Wieliczka – Rynek · Grafik | Grafikomat". */
export function useLocationTitle(screen: string, locationId: string) {
  const location = useLocationDetail(locationId)
  const name = location.data?.status === 200 ? (location.data.data as LocationOut).name : undefined
  usePageTitle(name ? `${name} · ${screen}` : screen)
}
