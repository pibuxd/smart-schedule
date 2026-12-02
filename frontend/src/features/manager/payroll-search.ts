/** Scope of a payroll handoff from the app. Keep both parameters through SMS login. */
export function payrollSearch(search: Record<string, unknown>): { firma?: string; miesiac?: string } {
  return {
    firma: search.firma == null ? undefined : String(search.firma),
    miesiac: search.miesiac == null ? undefined : String(search.miesiac),
  }
}
