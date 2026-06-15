import { useState } from 'react'
import { DEFAULT_REPO, REPOS } from '../data/seed'

export interface RepoState {
  repo: string
  repos: string[]
  setRepo: (r: string) => void
}

export function useRepo(): RepoState {
  const [repo, setRepo] = useState(DEFAULT_REPO)
  return { repo, repos: REPOS, setRepo }
}
