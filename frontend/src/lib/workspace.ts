import { useOutletContext } from 'react-router-dom'
import type { Identity } from './auth'

export interface Workspace {
  user: Identity
  datasetId: string | undefined
  setDatasetId: (id: string) => void
}
export function useWorkspace() { return useOutletContext<Workspace>() }
