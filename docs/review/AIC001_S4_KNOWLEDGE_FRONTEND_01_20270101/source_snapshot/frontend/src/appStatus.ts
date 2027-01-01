export interface StageOneSummary {
  projectName: string
  version: string
  stage: string
  status: string
  description: string
  completedTools: string[]
}

export function getStageOneSummary(): StageOneSummary {
  return {
    projectName: 'AI-COMPANY',
    version: 'V2.0',
    stage: 'S4 知识库（增量）',
    status: '最小知识前端已接入，待独立审查与创始人验收',
    description:
      '此页面提供登录、知识文档列表/检索/详情、上传抽取、创建/编辑与归档的最小知识库工作区；不代表 S4 阶段验收通过。',
    completedTools: ['React 19', 'TypeScript', 'Vite 8', '知识库 API'],
  }
}
