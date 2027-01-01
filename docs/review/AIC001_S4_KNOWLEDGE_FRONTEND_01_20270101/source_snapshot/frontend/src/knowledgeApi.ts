import { ApiError } from './knowledge.ts'

const configuredBase = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'

export const API_BASE = configuredBase.replace(/\/$/, '')

export interface AuthUser {
  id: string
  email: string
  display_name: string
  role: string
  department_id: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in_minutes: number
}

export interface KnowledgeDocSummary {
  id: string
  project_id: string | null
  title: string
  excerpt: string | null
  source_uri: string | null
  mime_type: string
  checksum_sha256: string
  tags: string[]
  version: number
  is_archived: boolean
  uploaded_by_id: string | null
  created_at: string
  updated_at: string
}

export interface KnowledgeDoc extends KnowledgeDocSummary {
  content: string
}

export interface KnowledgeSearchItem extends KnowledgeDocSummary {
  score: number
  match_excerpt: string
}

export interface KnowledgeListResponse {
  items: KnowledgeDocSummary[]
  total: number
  limit: number
  offset: number
}

export interface KnowledgeSearchResponse {
  items: KnowledgeSearchItem[]
  total: number
  limit: number
  offset: number
}

export interface KnowledgeDocCreateInput {
  title: string
  content: string
  excerpt?: string | null
  source_uri?: string | null
  mime_type?: string
  tags?: string[]
  project_id?: string | null
}

export interface KnowledgeDocUpdateInput {
  title?: string
  content?: string
  excerpt?: string | null
  source_uri?: string | null
  mime_type?: string
  tags?: string[]
}

export interface UploadKnowledgeInput {
  file: File
  title?: string
  projectId?: string
  tags?: string[]
  sourceUri?: string
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text) as unknown
    } catch {
      payload = text
    }
  }
  if (!response.ok) {
    const detail =
      payload && typeof payload === 'object' && 'detail' in payload
        ? (payload as { detail: unknown }).detail
        : payload
    throw new ApiError(response.status, detail)
  }
  return payload as T
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  return request<TokenResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export async function getMe(token: string): Promise<AuthUser> {
  return request<AuthUser>('/auth/me', {}, token)
}

function queryString(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      search.set(key, String(value))
    }
  }
  const value = search.toString()
  return value ? `?${value}` : ''
}

export async function listKnowledgeDocs(
  token: string,
  options: { projectId?: string; limit: number; offset: number },
): Promise<KnowledgeListResponse> {
  const query = queryString({
    project_id: options.projectId,
    limit: options.limit,
    offset: options.offset,
  })
  return request<KnowledgeListResponse>(`/knowledge/docs${query}`, {}, token)
}

export async function searchKnowledgeDocs(
  token: string,
  search: string,
  options: { projectId?: string; limit: number; offset: number },
): Promise<KnowledgeSearchResponse> {
  const query = queryString({
    q: search,
    project_id: options.projectId,
    limit: options.limit,
    offset: options.offset,
  })
  return request<KnowledgeSearchResponse>(`/knowledge/search${query}`, {}, token)
}

export async function getKnowledgeDoc(token: string, id: string): Promise<KnowledgeDoc> {
  return request<KnowledgeDoc>(`/knowledge/docs/${encodeURIComponent(id)}`, {}, token)
}

export async function createKnowledgeDoc(
  token: string,
  payload: KnowledgeDocCreateInput,
): Promise<KnowledgeDoc> {
  return request<KnowledgeDoc>(
    '/knowledge/docs',
    { method: 'POST', body: JSON.stringify(payload) },
    token,
  )
}

export async function updateKnowledgeDoc(
  token: string,
  id: string,
  payload: KnowledgeDocUpdateInput,
): Promise<KnowledgeDoc> {
  return request<KnowledgeDoc>(
    `/knowledge/docs/${encodeURIComponent(id)}`,
    { method: 'PATCH', body: JSON.stringify(payload) },
    token,
  )
}

export async function archiveKnowledgeDoc(token: string, id: string): Promise<void> {
  await request<void>(`/knowledge/docs/${encodeURIComponent(id)}`, { method: 'DELETE' }, token)
}

export function buildUploadFormData(input: UploadKnowledgeInput): FormData {
  const form = new FormData()
  form.append('file', input.file)
  if (input.title?.trim()) {
    form.append('title', input.title.trim())
  }
  if (input.projectId?.trim()) {
    form.append('project_id', input.projectId.trim())
  }
  for (const tag of input.tags ?? []) {
    form.append('tags', tag)
  }
  if (input.sourceUri?.trim()) {
    form.append('source_uri', input.sourceUri.trim())
  }
  return form
}

export async function uploadKnowledgeDoc(
  token: string,
  input: UploadKnowledgeInput,
): Promise<KnowledgeDoc> {
  return request<KnowledgeDoc>(
    '/knowledge/docs/upload',
    { method: 'POST', body: buildUploadFormData(input) },
    token,
  )
}
