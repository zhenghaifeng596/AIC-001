import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { errorMessage, formatDate, parseTags, shortId } from './knowledge.ts'
import type {
  AuthUser,
  KnowledgeDoc,
  KnowledgeDocSummary,
  KnowledgeSearchItem,
} from './knowledgeApi.ts'
import {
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

const TOKEN_KEY = 'aic001.access_token'
const PAGE_SIZE = 20
const ALLOWED_UPLOAD_ACCEPT =
  '.txt,.md,.markdown,.csv,.tsv,.json,.log,.yaml,.yml,.xml,.html,.htm,.pdf,.docx'

type ListItem = KnowledgeDocSummary | KnowledgeSearchItem
type FormMode = 'none' | 'create' | 'upload'

function isSearchItem(item: ListItem): item is KnowledgeSearchItem {
  return 'match_excerpt' in item
}

function readStoredToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

function storeToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_KEY, token)
    } else {
      window.sessionStorage.removeItem(TOKEN_KEY)
    }
  } catch {
    // Storage may be unavailable; the in-memory session still works.
  }
}

function TagList({ tags }: { tags: string[] }) {
  if (tags.length === 0) {
    return null
  }
  return (
    <div className="tag-list">
      {tags.map((tag) => (
        <span className="tag" key={tag}>
          {tag}
        </span>
      ))}
    </div>
  )
}

export default function KnowledgeWorkspace() {
  const [token, setToken] = useState<string | null>(() => readStoredToken())
  const [user, setUser] = useState<AuthUser | null>(null)
  const [checkingSession, setCheckingSession] = useState(Boolean(token))
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [authError, setAuthError] = useState('')
  const [authBusy, setAuthBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    if (!token) {
      return
    }
    setCheckingSession(true)
    getMe(token)
      .then((me) => {
        if (!cancelled) {
          setUser(me)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setAuthError(errorMessage(error))
          storeToken(null)
          setToken(null)
          setUser(null)
        }
      })
      .finally(() => {
        if (!cancelled) {
          setCheckingSession(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [token])

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAuthError('')
    if (!email.trim() || !password) {
      setAuthError('请输入邮箱和密码')
      return
    }
    setAuthBusy(true)
    try {
      const result = await login(email.trim(), password)
      storeToken(result.access_token)
      setAuthError('')
      setPassword('')
      setToken(result.access_token)
    } catch (error: unknown) {
      setAuthError(errorMessage(error))
    } finally {
      setAuthBusy(false)
    }
  }

  function handleLogout() {
    storeToken(null)
    setToken(null)
    setUser(null)
    setAuthError('')
  }

  if (checkingSession) {
    return (
      <main className="login-shell">
        <section className="panel login-panel">
          <p className="eyebrow">AI-COMPANY · S4 知识库</p>
          <h1>正在验证登录会话…</h1>
        </section>
      </main>
    )
  }

  if (!token || !user) {
    return (
      <main className="login-shell">
        <section className="panel login-panel" aria-labelledby="login-title">
          <p className="eyebrow">AI-COMPANY · S4 知识库</p>
          <h1 id="login-title">知识库工作台</h1>
          <p className="lead">使用已有账号登录，管理授权范围内的知识文档。</p>
          <p className="note">
            本页不会创建创始人或绕过权限；全局文档仅创始人/管理员可创建，项目文档仅项目所有者或创始人/管理员可管理。
          </p>
          <form className="form-grid" onSubmit={handleLogin}>
            <label>
              邮箱
              <input
                autoComplete="username"
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </label>
            <label>
              密码
              <input
                autoComplete="current-password"
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </label>
            {authError ? (
              <p className="error-box" role="alert">
                {authError}
              </p>
            ) : null}
            <button className="primary-button" type="submit" disabled={authBusy}>
              {authBusy ? '登录中…' : '登录'}
            </button>
          </form>
        </section>
      </main>
    )
  }

  return <KnowledgeDashboard token={token} user={user} onLogout={handleLogout} />
}

function KnowledgeDashboard({
  token,
  user,
  onLogout,
}: {
  token: string
  user: AuthUser
  onLogout: () => void
}) {
  const [docs, setDocs] = useState<ListItem[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [listLoading, setListLoading] = useState(false)
  const [listError, setListError] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [appliedQuery, setAppliedQuery] = useState('')
  const [projectInput, setProjectInput] = useState('')
  const [appliedProject, setAppliedProject] = useState('')
  const [reloadNonce, setReloadNonce] = useState(0)
  const [formMode, setFormMode] = useState<FormMode>('none')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<KnowledgeDoc | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')
  const [detailMode, setDetailMode] = useState<'view' | 'edit'>('view')
  const [archiveBusy, setArchiveBusy] = useState(false)
  const [notice, setNotice] = useState('')

  function refresh() {
    setReloadNonce((value) => value + 1)
  }

  useEffect(() => {
    let cancelled = false
    setListLoading(true)
    setListError('')
    const params = {
      projectId: appliedProject.trim() || undefined,
      limit: PAGE_SIZE,
      offset,
    }
    const load = appliedQuery.trim()
      ? searchKnowledgeDocs(token, appliedQuery.trim(), params)
      : listKnowledgeDocs(token, params)
    load
      .then((response) => {
        if (!cancelled) {
          setDocs(response.items)
          setTotal(response.total)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setDocs([])
          setTotal(0)
          setListError(errorMessage(error))
        }
      })
      .finally(() => {
        if (!cancelled) {
          setListLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [token, appliedQuery, appliedProject, offset, reloadNonce])

  useEffect(() => {
    let cancelled = false
    if (!selectedId) {
      setDetail(null)
      setDetailError('')
      setDetailLoading(false)
      return
    }
    setDetailLoading(true)
    setDetailError('')
    setDetailMode('view')
    setDetail(null)
    getKnowledgeDoc(token, selectedId)
      .then((doc) => {
        if (!cancelled) {
          setDetail(doc)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setDetail(null)
          setDetailError(errorMessage(error))
        }
      })
      .finally(() => {
        if (!cancelled) {
          setDetailLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [token, selectedId])

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setOffset(0)
    setAppliedQuery(searchInput.trim())
    setAppliedProject(projectInput.trim())
  }

  function clearFilters() {
    setSearchInput('')
    setProjectInput('')
    setAppliedQuery('')
    setAppliedProject('')
    setOffset(0)
  }

  function handleCreated(doc: KnowledgeDoc) {
    setFormMode('none')
    setNotice('知识文档已创建')
    setOffset(0)
    setSelectedId(doc.id)
    refresh()
  }

  function handleUploaded(doc: KnowledgeDoc) {
    setFormMode('none')
    setNotice('文件已上传并抽取正文')
    setOffset(0)
    setSelectedId(doc.id)
    refresh()
  }

  function handleUpdated(doc: KnowledgeDoc) {
    setDetail(doc)
    setDetailMode('view')
    setNotice('知识文档已更新')
    refresh()
  }

  async function handleArchive() {
    if (!detail) {
      return
    }
    if (!window.confirm(`确认归档知识文档“${detail.title}”？归档后普通列表将不再显示。`)) {
      return
    }
    setArchiveBusy(true)
    setDetailError('')
    try {
      await archiveKnowledgeDoc(token, detail.id)
      setSelectedId(null)
      setDetail(null)
      setDetailMode('view')
      setNotice('知识文档已归档')
      setOffset(0)
      refresh()
    } catch (error: unknown) {
      setDetailError(errorMessage(error))
    } finally {
      setArchiveBusy(false)
    }
  }

  const rangeStart = total === 0 ? 0 : offset + 1
  const rangeEnd = Math.min(offset + PAGE_SIZE, total)

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">AI-COMPANY · S4 知识库</p>
          <h1>知识库工作台</h1>
          <p className="header-note">
            最小知识前端：登录、检索、查看、上传抽取、创建、编辑与归档。
          </p>
        </div>
        <div className="user-box">
          <span>
            {user.display_name} · {user.role}
          </span>
          <button className="secondary-button" type="button" onClick={onLogout}>
            退出登录
          </button>
        </div>
      </header>

      {notice ? (
        <p className="notice-box" role="status">
          {notice}
        </p>
      ) : null}

      <main className="workspace-grid">
        <section className="panel library-panel" aria-labelledby="library-title">
          <div className="panel-heading">
            <div>
              <h2 id="library-title">授权知识文档</h2>
              <p className="panel-note">
                仅显示当前账号有权读取的文档；项目过滤可留空。
              </p>
            </div>
            <span className="count-badge">共 {total} 条</span>
          </div>

          <form className="toolbar" onSubmit={handleSearch}>
            <input
              aria-label="检索知识文档"
              placeholder="关键词检索，例如：客户、流程、验收"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            <input
              aria-label="项目 UUID 过滤"
              placeholder="项目 UUID（可选）"
              value={projectInput}
              onChange={(event) => setProjectInput(event.target.value)}
            />
            <button className="primary-button" type="submit">
              检索
            </button>
            <button className="secondary-button" type="button" onClick={clearFilters}>
              清空
            </button>
          </form>

          <div className="action-row">
            <button
              className="secondary-button"
              type="button"
              onClick={() => setFormMode(formMode === 'create' ? 'none' : 'create')}
            >
              {formMode === 'create' ? '收起新建' : '新建文本'}
            </button>
            <button
              className="secondary-button"
              type="button"
              onClick={() => setFormMode(formMode === 'upload' ? 'none' : 'upload')}
            >
              {formMode === 'upload' ? '收起上传' : '上传文件'}
            </button>
            <button className="secondary-button" type="button" onClick={refresh}>
              刷新列表
            </button>
          </div>

          {formMode === 'create' ? (
            <CreateDocForm
              token={token}
              defaultProjectId={appliedProject}
              onCancel={() => setFormMode('none')}
              onCreated={handleCreated}
            />
          ) : null}
          {formMode === 'upload' ? (
            <UploadDocForm
              token={token}
              defaultProjectId={appliedProject}
              onCancel={() => setFormMode('none')}
              onUploaded={handleUploaded}
            />
          ) : null}

          {listError ? (
            <p className="error-box" role="alert">
              {listError}
            </p>
          ) : null}

          <div className="doc-list" aria-busy={listLoading}>
            {listLoading ? <p className="empty-state">正在加载知识文档…</p> : null}
            {!listLoading && docs.length === 0 && !listError ? (
              <p className="empty-state">暂无匹配的知识文档。</p>
            ) : null}
            {docs.map((item) => (
              <button
                className={`doc-card ${selectedId === item.id ? 'is-selected' : ''}`}
                type="button"
                key={item.id}
                onClick={() => {
                  setNotice('')
                  setSelectedId(item.id)
                }}
              >
                <span className="doc-card-title">
                  <strong>{item.title}</strong>
                  <span className="version-badge">v{item.version}</span>
                  {item.is_archived ? <span className="archived-badge">已归档</span> : null}
                </span>
                <span className="doc-excerpt">
                  {isSearchItem(item) ? item.match_excerpt : item.excerpt || '暂无摘要'}
                </span>
                <span className="doc-meta">
                  {isSearchItem(item) ? <span className="score-badge">相关度 {item.score}</span> : null}
                  <span>{shortId(item.project_id)}</span>
                  <span>{item.mime_type}</span>
                </span>
                <TagList tags={item.tags} />
              </button>
            ))}
          </div>

          <div className="pagination">
            <span>
              {rangeStart}–{rangeEnd} / {total}
            </span>
            <div className="pagination-actions">
              <button
                className="secondary-button"
                type="button"
                disabled={offset === 0 || listLoading}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
              >
                上一页
              </button>
              <button
                className="secondary-button"
                type="button"
                disabled={offset + PAGE_SIZE >= total || listLoading}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                下一页
              </button>
            </div>
          </div>
        </section>

        <aside className="panel detail-panel" aria-labelledby="detail-title">
          <h2 id="detail-title">文档详情</h2>
          {!selectedId ? (
            <p className="empty-state">从左侧选择一条知识文档查看正文与元数据。</p>
          ) : null}
          {detailLoading ? <p className="empty-state">正在加载文档详情…</p> : null}
          {detailError ? (
            <p className="error-box" role="alert">
              {detailError}
            </p>
          ) : null}
          {detail && detailMode === 'view' ? (
            <div className="detail-body">
              <div className="detail-heading">
                <div>
                  <h3>{detail.title}</h3>
                  <TagList tags={detail.tags} />
                </div>
                <div className="detail-actions">
                  <button
                    className="secondary-button"
                    type="button"
                    onClick={() => setDetailMode('edit')}
                  >
                    编辑
                  </button>
                  {!detail.is_archived ? (
                    <button
                      className="danger-button"
                      type="button"
                      disabled={archiveBusy}
                      onClick={() => {
                        void handleArchive()
                      }}
                    >
                      {archiveBusy ? '归档中…' : '归档'}
                    </button>
                  ) : null}
                </div>
              </div>
              <p className="excerpt-box">{detail.excerpt || '暂无摘要'}</p>
              <pre className="detail-content">{detail.content}</pre>
              <dl className="meta-grid">
                <div>
                  <dt>项目</dt>
                  <dd>{detail.project_id ? detail.project_id : '未归属项目（全局）'}</dd>
                </div>
                <div>
                  <dt>版本 / 状态</dt>
                  <dd>
                    v{detail.version} · {detail.is_archived ? '已归档' : '可读'}
                  </dd>
                </div>
                <div>
                  <dt>MIME</dt>
                  <dd>{detail.mime_type}</dd>
                </div>
                <div>
                  <dt>来源</dt>
                  <dd className="break-all">{detail.source_uri || '未记录'}</dd>
                </div>
                <div>
                  <dt>上传者</dt>
                  <dd>{shortId(detail.uploaded_by_id)}</dd>
                </div>
                <div>
                  <dt>更新时间</dt>
                  <dd>{formatDate(detail.updated_at)}</dd>
                </div>
                <div className="meta-full">
                  <dt>内容 SHA256</dt>
                  <dd className="break-all">{detail.checksum_sha256}</dd>
                </div>
              </dl>
            </div>
          ) : null}
          {detail && detailMode === 'edit' ? (
            <EditDocForm
              key={`${detail.id}-${detail.updated_at}`}
              token={token}
              doc={detail}
              onCancel={() => setDetailMode('view')}
              onUpdated={handleUpdated}
            />
          ) : null}
        </aside>
      </main>
    </div>
  )
}

function CreateDocForm({
  token,
  defaultProjectId,
  onCancel,
  onCreated,
}: {
  token: string
  defaultProjectId: string
  onCancel: () => void
  onCreated: (doc: KnowledgeDoc) => void
}) {
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [projectId, setProjectId] = useState(defaultProjectId)
  const [tags, setTags] = useState('')
  const [mimeType, setMimeType] = useState('text/plain')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (!title.trim() || !content.trim()) {
      setError('标题和正文不能为空')
      return
    }
    setBusy(true)
    try {
      const doc = await createKnowledgeDoc(token, {
        title: title.trim(),
        content,
        project_id: projectId.trim() || null,
        tags: parseTags(tags),
        mime_type: mimeType,
      })
      onCreated(doc)
    } catch (err: unknown) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <h3>新建文本知识文档</h3>
      <div className="form-row">
        <label>
          标题
          <input
            maxLength={240}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            required
          />
        </label>
        <label>
          MIME 类型
          <select value={mimeType} onChange={(event) => setMimeType(event.target.value)}>
            <option value="text/plain">text/plain</option>
            <option value="text/markdown">text/markdown</option>
          </select>
        </label>
      </div>
      <label>
        正文
        <textarea
          rows={6}
          value={content}
          onChange={(event) => setContent(event.target.value)}
          required
        />
      </label>
      <div className="form-row">
        <label>
          项目 UUID（可选）
          <input
            placeholder="留空表示全局文档；成员需填写自有项目"
            value={projectId}
            onChange={(event) => setProjectId(event.target.value)}
          />
        </label>
        <label>
          标签（逗号分隔）
          <input
            placeholder="例如：客户,流程"
            value={tags}
            onChange={(event) => setTags(event.target.value)}
          />
        </label>
      </div>
      {error ? (
        <p className="error-box" role="alert">
          {error}
        </p>
      ) : null}
      <div className="form-actions">
        <button className="primary-button" type="submit" disabled={busy}>
          {busy ? '创建中…' : '创建文档'}
        </button>
        <button className="secondary-button" type="button" onClick={onCancel}>
          取消
        </button>
      </div>
    </form>
  )
}

function UploadDocForm({
  token,
  defaultProjectId,
  onCancel,
  onUploaded,
}: {
  token: string
  defaultProjectId: string
  onCancel: () => void
  onUploaded: (doc: KnowledgeDoc) => void
}) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [projectId, setProjectId] = useState(defaultProjectId)
  const [tags, setTags] = useState('')
  const [sourceUri, setSourceUri] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (!file) {
      setError('请先选择要上传的文件')
      return
    }
    setBusy(true)
    try {
      const doc = await uploadKnowledgeDoc(token, {
        file,
        title: title.trim() || undefined,
        projectId: projectId.trim() || undefined,
        tags: parseTags(tags),
        sourceUri: sourceUri.trim() || undefined,
      })
      onUploaded(doc)
    } catch (err: unknown) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <h3>上传文件并抽取正文</h3>
      <p className="panel-note">
        支持文本、Markdown、CSV、JSON、YAML、XML、HTML、PDF、DOCX；最大 10 MiB。仅保存抽取后的文本与元数据，不保留原始二进制文件。
      </p>
      <label>
        文件
        <input
          accept={ALLOWED_UPLOAD_ACCEPT}
          type="file"
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          required
        />
      </label>
      <div className="form-row">
        <label>
          标题（可选）
          <input
            maxLength={240}
            placeholder="留空时使用文件名"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <label>
          项目 UUID（可选）
          <input
            placeholder="留空表示全局文档；成员需填写自有项目"
            value={projectId}
            onChange={(event) => setProjectId(event.target.value)}
          />
        </label>
      </div>
      <div className="form-row">
        <label>
          标签（逗号分隔）
          <input
            placeholder="例如：上传,资料"
            value={tags}
            onChange={(event) => setTags(event.target.value)}
          />
        </label>
        <label>
          来源 URI（可选）
          <input
            placeholder="留空时使用内容哈希；不能包含用户名/密码"
            value={sourceUri}
            onChange={(event) => setSourceUri(event.target.value)}
          />
        </label>
      </div>
      {error ? (
        <p className="error-box" role="alert">
          {error}
        </p>
      ) : null}
      <div className="form-actions">
        <button className="primary-button" type="submit" disabled={busy}>
          {busy ? '上传抽取中…' : '上传并抽取'}
        </button>
        <button className="secondary-button" type="button" onClick={onCancel}>
          取消
        </button>
      </div>
    </form>
  )
}

function EditDocForm({
  token,
  doc,
  onCancel,
  onUpdated,
}: {
  token: string
  doc: KnowledgeDoc
  onCancel: () => void
  onUpdated: (doc: KnowledgeDoc) => void
}) {
  const [title, setTitle] = useState(doc.title)
  const [content, setContent] = useState(doc.content)
  const [excerpt, setExcerpt] = useState(doc.excerpt ?? '')
  const [tags, setTags] = useState(doc.tags.join(', '))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (!title.trim() || !content.trim()) {
      setError('标题和正文不能为空')
      return
    }
    setBusy(true)
    try {
      const updated = await updateKnowledgeDoc(token, doc.id, {
        title: title.trim(),
        content,
        excerpt: excerpt.trim() ? excerpt.trim() : null,
        tags: parseTags(tags),
      })
      onUpdated(updated)
    } catch (err: unknown) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <h3>编辑知识文档</h3>
      <label>
        标题
        <input
          maxLength={240}
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          required
        />
      </label>
      <label>
        正文
        <textarea
          rows={10}
          value={content}
          onChange={(event) => setContent(event.target.value)}
          required
        />
      </label>
      <label>
        摘要（留空则由服务端从正文重新生成）
        <input
          maxLength={1000}
          value={excerpt}
          onChange={(event) => setExcerpt(event.target.value)}
        />
      </label>
      <label>
        标签（逗号分隔）
        <input value={tags} onChange={(event) => setTags(event.target.value)} />
      </label>
      {error ? (
        <p className="error-box" role="alert">
          {error}
        </p>
      ) : null}
      <div className="form-actions">
        <button className="primary-button" type="submit" disabled={busy}>
          {busy ? '保存中…' : '保存修改'}
        </button>
        <button className="secondary-button" type="button" onClick={onCancel}>
          取消
        </button>
      </div>
    </form>
  )
}
