import { describe, expect, it } from 'vitest'

import { ApiError, errorMessage } from './knowledge.ts'
import {
  API_BASE,
  archiveKnowledgeDoc,
  createKnowledgeDoc,
  getKnowledgeDoc,
  getMe,
  listKnowledgeDocs,
  login,
  searchKnowledgeDocs,
  updateKnowledgeDoc,
  uploadKnowledgeDoc,
} from './knowledgeApi.ts'

const e2eBase = import.meta.env.VITE_S4_E2E_BASE_URL
const e2eEmail = import.meta.env.VITE_S4_E2E_EMAIL
const e2ePassword = import.meta.env.VITE_S4_E2E_PASSWORD
const hasE2E = Boolean(e2eBase && e2eEmail && e2ePassword)
const describeE2E = hasE2E ? describe : describe.skip

describeE2E('S4 前端到知识 API 端到端', () => {
  it('完成登录、创建、上传抽取、检索、详情、编辑、归档、错误与权限拒绝', async () => {
    expect(API_BASE).toBe(e2eBase)
    const auth = await login(e2eEmail!, e2ePassword!)
    const me = await getMe(auth.access_token)
    expect(me.is_active).toBe(true)

    const suffix = Date.now()
    const textMarker = `AIC-FRONTEND-E2E-TEXT-${suffix}`
    const uploadMarker = `AIC-FRONTEND-E2E-UPLOAD-${suffix}`
    const created = await createKnowledgeDoc(auth.access_token, {
      title: `前端E2E文本-${suffix}`,
      content: `${textMarker} 文本内容`,
      tags: ['e2e', '文本'],
    })
    expect(created.title).toContain('前端E2E文本')

    const file = new File([`${uploadMarker} 上传抽取正文`], 'frontend-e2e.txt', {
      type: 'text/plain',
    })
    const uploaded = await uploadKnowledgeDoc(auth.access_token, {
      file,
      title: `前端E2E上传-${suffix}`,
      tags: ['e2e', '上传'],
    })
    expect(uploaded.content).toContain(uploadMarker)
    expect(uploaded.source_uri).toMatch(/^upload:\/\/sha256\/[0-9a-f]{64}$/)
    expect(uploaded.source_uri).not.toContain('frontend-e2e.txt')

    const list = await listKnowledgeDocs(auth.access_token, { limit: 50, offset: 0 })
    expect(list.items.some((item) => item.id === uploaded.id)).toBe(true)
    const search = await searchKnowledgeDocs(auth.access_token, uploadMarker, {
      limit: 20,
      offset: 0,
    })
    expect(search.total).toBe(1)
    expect(search.items[0]?.id).toBe(uploaded.id)

    const detail = await getKnowledgeDoc(auth.access_token, uploaded.id)
    expect(detail.content).toContain(uploadMarker)
    const updated = await updateKnowledgeDoc(auth.access_token, uploaded.id, {
      title: `前端E2E上传-已更新-${suffix}`,
      content: `${uploadMarker} 更新正文`,
      excerpt: '前端E2E更新摘要',
      tags: ['e2e', '更新'],
    })
    expect(updated.version).toBe(2)
    expect(updated.title).toContain('已更新')

    await archiveKnowledgeDoc(auth.access_token, uploaded.id)
    const afterArchive = await searchKnowledgeDocs(auth.access_token, uploadMarker, {
      limit: 20,
      offset: 0,
    })
    expect(afterArchive.total).toBe(0)
    const archivedDetail = await getKnowledgeDoc(auth.access_token, uploaded.id)
    expect(archivedDetail.is_archived).toBe(true)

    const invalidFile = new File(['MZ'], 'bad.exe', { type: 'application/octet-stream' })
    await expect(
      uploadKnowledgeDoc(auth.access_token, { file: invalidFile }),
    ).rejects.toMatchObject({ status: 415 })
    await expect(
      createKnowledgeDoc(auth.access_token, {
        title: '非法来源',
        content: '非法来源',
        source_uri: 'https://user:pass@example.com/document',
      }),
    ).rejects.toMatchObject({ status: 422 })

    const memberEmail = `frontend-e2e-member-${suffix}@example.com`
    const memberPassword = `FrontendE2e${suffix}!`
    const memberResponse = await fetch(`${API_BASE}/users`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${auth.access_token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        email: memberEmail,
        display_name: '前端E2E成员',
        password: memberPassword,
        role: 'member',
      }),
    })
    expect(memberResponse.status).toBe(201)
    const memberAuth = await login(memberEmail, memberPassword)
    const memberList = await listKnowledgeDocs(memberAuth.access_token, {
      limit: 50,
      offset: 0,
    })
    expect(memberList.items.some((item) => item.id === created.id)).toBe(true)
    const deniedFile = new File(['拒绝测试'], 'member-global.txt', { type: 'text/plain' })
    try {
      await uploadKnowledgeDoc(memberAuth.access_token, { file: deniedFile })
      throw new Error('成员全局上传应被拒绝')
    } catch (error: unknown) {
      expect(error).toBeInstanceOf(ApiError)
      expect(errorMessage(error)).toContain('创始人或管理员')
    }
  })
})
