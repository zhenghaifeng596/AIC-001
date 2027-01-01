import './App.css'

import { useEffect } from 'react'

import { getStageOneSummary } from './appStatus.ts'
import KnowledgeWorkspace from './KnowledgeWorkspace.tsx'

const summary = getStageOneSummary()

function App() {
  useEffect(() => {
    document.title = `${summary.projectName} · ${summary.stage}`
  }, [])

  return <KnowledgeWorkspace />
}

export default App
