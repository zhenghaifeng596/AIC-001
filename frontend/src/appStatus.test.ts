import { describe, expect, it } from 'vitest'

import { getStageOneSummary } from './appStatus.ts'

describe('S4 知识库前端状态', () => {
  it('返回 AI-COMPANY 的身份和当前阶段', () => {
    const summary = getStageOneSummary()

    expect(summary.projectName).toBe('AI-COMPANY')
    expect(summary.version).toBe('V2.0')
    expect(summary.stage).toContain('S4')
  })

  it('明确说明最小知识前端不代表阶段验收通过', () => {
    const summary = getStageOneSummary()

    expect(summary.description).toContain('不代表 S4 阶段验收通过')
    expect(summary.completedTools).toContain('React 19')
  })
})
