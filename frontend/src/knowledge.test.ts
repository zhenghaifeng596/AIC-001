import { describe, expect, it } from 'vitest'

import {
  ApiError,
  describeDetail,
  errorMessage,
  formatDate,
  parseTags,
  shortId,
} from './knowledge.ts'
import { API_BASE, buildUploadFormData } from './knowledgeApi.ts'

describe('知识库前端辅助逻辑', () => {
  it('解析中英文逗号标签并去重', () => {
    expect(parseTags('客户, 流程，客户,  ,验收')).toEqual(['客户', '流程', '验收'])
    expect(parseTags('')).toEqual([])
  })

  it('格式化 API 错误信息', () => {
    expect(describeDetail('无权限')).toBe('无权限')
    expect(describeDetail([{ msg: '标题不能为空' }, { msg: 'MIME 类型错误' }])).toBe(
      '标题不能为空；MIME 类型错误',
    )
    expect(describeDetail({ code: 'knowledge_error', message: '知识库错误' })).toBe('知识库错误')
    expect(errorMessage(new ApiError(403, '无权访问'))).toBe('无权访问')
    expect(errorMessage(new Error('网络错误'))).toBe('网络错误')
  })

  it('格式化日期和短 ID', () => {
    expect(formatDate(null)).toBe('—')
    expect(formatDate('not-a-date')).toBe('not-a-date')
    expect(shortId(null)).toBe('未归属项目')
    expect(shortId('1234567890abcdef')).toBe('12345678…')
    expect(shortId('short')).toBe('short')
  })

  it('构造上传表单时不伪造来源 URI 或空字段', () => {
    const file = new File(['AIC-上传测试'], '资料.txt', { type: 'text/plain' })
    const form = buildUploadFormData({
      file,
      title: ' 上传标题 ',
      projectId: ' project-1 ',
      tags: ['上传', '资料'],
      sourceUri: '  ',
    })
    expect(API_BASE).toBe('/api/v1')
    expect(form.get('file')).toBeInstanceOf(File)
    expect(form.get('title')).toBe('上传标题')
    expect(form.get('project_id')).toBe('project-1')
    expect(form.getAll('tags')).toEqual(['上传', '资料'])
    expect(form.get('source_uri')).toBeNull()
  })
})
