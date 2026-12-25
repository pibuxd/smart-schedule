import { useQueryClient } from '@tanstack/react-query'

/** A button that reads everything again, as after a change or when the connection comes back. */
export function ReadAgain() {
  const queryClient = useQueryClient()
  return <button onClick={() => void queryClient.invalidateQueries()}>czytaj</button>
}
