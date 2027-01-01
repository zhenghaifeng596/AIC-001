from __future__ import annotations

import hashlib
import io
import json
import logging
import os
from collections.abc import Iterator
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.base import Base
from ai_company.db.models import KnowledgeDoc, Project
from ai_company.main import create_app
from ai_company.services import knowledge as knowledge_service

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要已迁移的隔离 PostgreSQL 测试库",
    ),
]

FOUNDER = {
    "email": "knowledge-founder@example.com",
    "display_name": "知识库测试创始人",
    "password": "KnowledgeFounderPass123!",
}
MEMBER = {
    "email": "knowledge-member@example.com",
    "display_name": "知识库测试成员",
    "password": "KnowledgeMemberPass123!",
}
TOKEN = "AIC-KB-TOKEN-20261231-A"
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="knowledge-api-test-jwt-secret-" + "k" * 40,
        access_token_expire_minutes=60,
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
    )


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def client(api_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(api_settings)) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    _truncate_all(api_engine)
    try:
        yield
    finally:
        _truncate_all(api_engine)


def _truncate_all(engine: Engine) -> None:
    names = ", ".join(f'"{name}"' for name in ALL_TABLE_NAMES)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))


def _bootstrap(client: TestClient) -> tuple[dict[str, object], dict[str, str]]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    token = client.post(
        f"{API}/auth/login",
        json={"email": FOUNDER["email"], "password": FOUNDER["password"]},
    )
    assert token.status_code == 200, token.text
    return response.json(), {"Authorization": f"Bearer {token.json()['access_token']}"}


def _create_member(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    email: str,
) -> tuple[dict[str, object], dict[str, str]]:
    response = client.post(
        f"{API}/users",
        headers=admin_headers,
        json={**MEMBER, "email": email, "role": "member"},
    )
    assert response.status_code == 201, response.text
    login = client.post(
        f"{API}/auth/login",
        json={"email": email, "password": MEMBER["password"]},
    )
    assert login.status_code == 200, login.text
    return response.json(), {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_project(engine: Engine, name: str, owner_id: str) -> str:
    with Session(engine) as db:
        project = Project(name=name, owner_id=UUID(owner_id))
        db.add(project)
        db.commit()
        db.refresh(project)
        return str(project.id)


def _create_document(
    client: TestClient,
    headers: dict[str, str],
    *,
    title: str = "AIC-KB-TEST-001",
    content: str = f"知识库验收文档，唯一标记 {TOKEN}。",
    project_id: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "title": title,
        "content": content,
        "source_uri": f"doc://{title}",
        "tags": ["kb", "验收"],
        "mime_type": "text/plain",
    }
    if project_id is not None:
        payload["project_id"] = project_id
    response = client.post(f"{API}/knowledge/docs", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _audit_events(audit_info: object) -> list[dict[str, object]]:
    events: list[dict[str, object]] = []
    for call in audit_info.call_args_list:  # type: ignore[attr-defined]
        message = call.args[0]
        events.append(json.loads(message))
    return events


def _audit_messages(audit_info: object) -> str:
    return "\n".join(
        str(call.args[0])
        for call in audit_info.call_args_list  # type: ignore[attr-defined]
    )


def _build_pdf(text: str) -> bytes:
    content = f"BT /F1 12 Tf 72 72 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode())
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(output)


def _build_docx() -> bytes:
    document = Document()
    document.add_heading("AIC-KB-UPLOAD-DOCX-HEADING-20270101", level=1)
    document.add_paragraph("AIC-KB-UPLOAD-DOCX-MARKER-20270101 正文")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "列一"
    table.cell(0, 1).text = "列二"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_founder_document_lifecycle_search_and_audit(
    client: TestClient,
    api_engine: Engine,
) -> None:
    founder, headers = _bootstrap(client)
    content = f"知识库验收文档\n唯一标记 {TOKEN}\n结束"
    with patch.object(knowledge_service.audit_logger, "info") as audit_info:
        response = client.post(
            f"{API}/knowledge/docs",
            headers=headers,
            json={
                "title": "AIC-KB-TEST-001",
                "content": content,
                "source_uri": "doc://AIC-KB-TEST-001",
                "tags": ["kb", "验收"],
            },
        )
        assert response.status_code == 201, response.text
        created = response.json()
        doc_id = created["id"]
        assert created["version"] == 1
        assert created["is_archived"] is False
        assert created["uploaded_by_id"] == founder["id"]
        assert created["checksum_sha256"] == hashlib.sha256(content.encode("utf-8")).hexdigest()

        listed = client.get(f"{API}/knowledge/docs", headers=headers)
        assert listed.status_code == 200, listed.text
        assert listed.json()["total"] == 1
        assert listed.json()["items"][0]["id"] == doc_id
        assert "content" not in listed.json()["items"][0]

        detail = client.get(f"{API}/knowledge/docs/{doc_id}", headers=headers)
        assert detail.status_code == 200, detail.text
        assert detail.json()["content"] == content

        search = client.get(f"{API}/knowledge/search", headers=headers, params={"q": TOKEN})
        assert search.status_code == 200, search.text
        assert search.json()["total"] == 1
        assert search.json()["limit"] == 5
        top = search.json()["items"][0]
        assert top["id"] == doc_id
        assert top["source_uri"] == "doc://AIC-KB-TEST-001"
        assert TOKEN in top["match_excerpt"]
        assert top["score"] >= 1

        negative = client.get(
            f"{API}/knowledge/search",
            headers=headers,
            params={"q": "AIC-KB-NEGATIVE-999"},
        )
        assert negative.status_code == 200, negative.text
        assert negative.json()["total"] == 0
        assert negative.json()["items"] == []

        updated = client.patch(
            f"{API}/knowledge/docs/{doc_id}",
            headers=headers,
            json={
                "title": "AIC-KB-TEST-001 更新",
                "content": content + "\n补充内容",
                "tags": ["kb", "kb", " 验收 "],
            },
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["version"] == 2
        assert updated.json()["tags"] == ["kb", "验收"]
        assert updated.json()["checksum_sha256"] != created["checksum_sha256"]

        deleted = client.delete(f"{API}/knowledge/docs/{doc_id}", headers=headers)
        assert deleted.status_code == 204, deleted.text
        assert client.get(f"{API}/knowledge/docs", headers=headers).json()["total"] == 0
        assert (
            client.get(f"{API}/knowledge/search", headers=headers, params={"q": TOKEN}).json()[
                "total"
            ]
            == 0
        )
        archived_detail = client.get(f"{API}/knowledge/docs/{doc_id}", headers=headers)
        assert archived_detail.status_code == 200, archived_detail.text
        assert archived_detail.json()["is_archived"] is True

        events = _audit_events(audit_info)
        assert {"create", "read", "search", "update", "archive"} <= {
            event["action"] for event in events
        }
        assert {event["actor_user_id"] for event in events} == {founder["id"]}
        messages = _audit_messages(audit_info)
        assert TOKEN not in messages
        assert "AIC-KB-TEST-001" not in messages

    with Session(api_engine) as db:
        stored = db.get(KnowledgeDoc, UUID(doc_id))
        assert stored is not None
        assert stored.is_archived is True
        assert stored.version == 2


def test_project_scope_permissions_and_denials(
    client: TestClient,
    api_engine: Engine,
) -> None:
    founder, founder_headers = _bootstrap(client)
    member_one, member_one_headers = _create_member(
        client,
        founder_headers,
        email="knowledge-member-one@example.com",
    )
    member_two, member_two_headers = _create_member(
        client,
        founder_headers,
        email="knowledge-member-two@example.com",
    )
    founder_project_id = _create_project(
        api_engine,
        "Founder KB Project",
        str(founder["id"]),
    )
    member_project_id = _create_project(
        api_engine,
        "Member KB Project",
        str(member_one["id"]),
    )
    with patch.object(knowledge_service.audit_logger, "info") as audit_info:
        founder_doc = _create_document(
            client,
            founder_headers,
            content=f"项目一受限文档 {TOKEN}",
            project_id=founder_project_id,
        )
        founder_doc_url = f"{API}/knowledge/docs/{founder_doc['id']}"

        denied_read = client.get(founder_doc_url, headers=member_one_headers)
        assert denied_read.status_code == 403
        assert "项目一受限文档" not in denied_read.text

        denied_search = client.get(
            f"{API}/knowledge/search",
            headers=member_one_headers,
            params={"q": TOKEN, "project_id": founder_project_id},
        )
        assert denied_search.status_code == 403
        assert TOKEN not in denied_search.text

        scoped_search = client.get(
            f"{API}/knowledge/search",
            headers=member_one_headers,
            params={"q": TOKEN},
        )
        assert scoped_search.status_code == 200
        assert scoped_search.json()["total"] == 0
        assert scoped_search.json()["items"] == []
        assert TOKEN not in scoped_search.text

        denied_upload_other = client.post(
            f"{API}/knowledge/docs",
            headers=member_one_headers,
            json={
                "title": "越权上传",
                "content": TOKEN,
                "project_id": founder_project_id,
            },
        )
        assert denied_upload_other.status_code == 403
        denied_upload_global = client.post(
            f"{API}/knowledge/docs",
            headers=member_one_headers,
            json={"title": "越权全局文档", "content": TOKEN},
        )
        assert denied_upload_global.status_code == 403
        assert (
            client.patch(
                founder_doc_url,
                headers=member_one_headers,
                json={"title": "越权修改"},
            ).status_code
            == 403
        )
        assert (
            client.delete(
                founder_doc_url,
                headers=member_one_headers,
            ).status_code
            == 403
        )

        own_doc = _create_document(
            client,
            member_one_headers,
            title="AIC-KB-MEMBER-001",
            content="成员自有项目文档 AIC-KB-MEMBER-TOKEN-20261231-B",
            project_id=member_project_id,
        )
        own_doc_url = f"{API}/knowledge/docs/{own_doc['id']}"
        own_search = client.get(
            f"{API}/knowledge/search",
            headers=member_one_headers,
            params={"q": "AIC-KB-MEMBER-TOKEN-20261231-B"},
        )
        assert own_search.status_code == 200
        assert own_search.json()["total"] == 1
        assert own_search.json()["items"][0]["id"] == own_doc["id"]

        other_search = client.get(
            f"{API}/knowledge/search",
            headers=member_two_headers,
            params={"q": "AIC-KB-MEMBER-TOKEN-20261231-B"},
        )
        assert other_search.status_code == 200
        assert other_search.json()["total"] == 0
        assert client.get(own_doc_url, headers=member_two_headers).status_code == 403

        founder_search = client.get(
            f"{API}/knowledge/search",
            headers=founder_headers,
            params={"q": TOKEN},
        )
        assert founder_search.status_code == 200
        assert founder_search.json()["total"] == 1

        events = _audit_events(audit_info)
        denied_events = [event for event in events if event["outcome"] == "denied"]
        reasons = {
            (event["action"], event["details"]["reason"])  # type: ignore[index]
            for event in denied_events
        }
        assert ("read", "project_access_denied") in reasons
        assert ("search", "project_access_denied") in reasons
        assert ("create", "project_access_denied") in reasons
        assert ("create", "global_document_creation_requires_privileged_user") in reasons
        assert {event["actor_user_id"] for event in denied_events} == {
            member_one["id"],
            member_two["id"],
        }
        messages = _audit_messages(audit_info)
        assert TOKEN not in messages
        assert "AIC-KB-MEMBER-TOKEN-20261231-B" not in messages


def test_validation_authentication_and_missing_project(
    client: TestClient,
    api_engine: Engine,
) -> None:
    _founder, headers = _bootstrap(client)
    assert client.get(f"{API}/knowledge/docs").status_code == 401
    assert (
        client.post(
            f"{API}/knowledge/docs",
            json={"title": "未认证", "content": "未认证内容"},
        ).status_code
        == 401
    )
    assert client.get(f"{API}/knowledge/search", params={"q": TOKEN}).status_code == 401

    missing_project = client.post(
        f"{API}/knowledge/docs",
        headers=headers,
        json={
            "title": "不存在项目",
            "content": "项目不存在",
            "project_id": str(uuid4()),
        },
    )
    assert missing_project.status_code == 404

    invalid_payloads = [
        {"title": "", "content": "x"},
        {"title": "x", "content": ""},
        {"title": "x", "content": "x", "mime_type": "not-a-mime-type"},
        {"title": "x", "content": "x", "tags": ["   "]},
        {
            "title": "x",
            "content": "x",
            "source_uri": "https://user:pass@example.com/document",
        },
    ]
    for payload in invalid_payloads:
        response = client.post(f"{API}/knowledge/docs", headers=headers, json=payload)
        assert response.status_code == 422, (payload, response.text)

    for query in ("", "   ", "a" * 201):
        response = client.get(
            f"{API}/knowledge/search",
            headers=headers,
            params={"q": query},
        )
        assert response.status_code == 422, (query, response.text)

    doc = _create_document(client, headers)
    no_changes = client.patch(
        f"{API}/knowledge/docs/{doc['id']}",
        headers=headers,
        json={},
    )
    assert no_changes.status_code == 422
    nullable_required = client.patch(
        f"{API}/knowledge/docs/{doc['id']}",
        headers=headers,
        json={"title": None},
    )
    assert nullable_required.status_code == 422
    credential_source = client.patch(
        f"{API}/knowledge/docs/{doc['id']}",
        headers=headers,
        json={"source_uri": "https://user:pass@example.com/document"},
    )
    assert credential_source.status_code == 422


def test_search_default_top_five(client: TestClient) -> None:
    _founder, headers = _bootstrap(client)
    with patch.object(knowledge_service.audit_logger, "info"):
        for index in range(6):
            _create_document(
                client,
                headers,
                title=f"AIC-KB-TOKEN-{index}",
                content=f"{TOKEN} 文档 {index}",
            )
        response = client.get(
            f"{API}/knowledge/search",
            headers=headers,
            params={"q": TOKEN},
        )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 6
    assert body["limit"] == 5
    assert len(body["items"]) == 5
    assert all(item["score"] >= 1 for item in body["items"])


def test_audit_logger_emits_structured_redacted_lines(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="ai_company.audit.knowledge")
    _founder, headers = _bootstrap(client)
    token = "AIC-KB-AUDIT-TOKEN-20261231"
    content = f"审计日志验证正文 {token}"
    created = _create_document(
        client,
        headers,
        title="AIC-KB-AUDIT-001",
        content=content,
    )
    assert (
        client.get(
            f"{API}/knowledge/docs/{created['id']}",
            headers=headers,
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"{API}/knowledge/search",
            headers=headers,
            params={"q": token},
        ).status_code
        == 200
    )

    audit_lines = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "ai_company.audit.knowledge"
        and "aic001.knowledge.audit/1.0" in record.getMessage()
    ]
    assert audit_lines
    actions = {event["action"] for event in audit_lines}
    assert {"create", "read", "search"} <= actions
    messages = "\n".join(record.getMessage() for record in caplog.records)
    assert token not in messages
    assert "审计日志验证正文" not in messages


def test_upload_extracts_text_pdf_and_docx_with_audit(
    client: TestClient,
    api_engine: Engine,
) -> None:
    founder, headers = _bootstrap(client)
    del api_engine
    text_marker = "AIC-KB-UPLOAD-TEXT-20270101"
    pdf_marker = "AIC-KB-UPLOAD-PDF-20270101"
    docx_marker = "AIC-KB-UPLOAD-DOCX-MARKER-20270101"
    text_content = f"{text_marker} 文本上传正文"
    with patch.object(knowledge_service.audit_logger, "info") as audit_info:
        text_response = client.post(
            f"{API}/knowledge/docs/upload",
            headers=headers,
            files={"file": ("upload-notes.txt", text_content.encode(), "text/plain")},
            data={"tags": ["upload", "验收"]},
        )
        assert text_response.status_code == 201, text_response.text
        text_doc = text_response.json()
        assert text_doc["title"] == "upload-notes"
        assert text_doc["content"] == text_content
        assert text_doc["mime_type"] == "text/plain"
        expected_upload_uri = (
            "upload://sha256/" + hashlib.sha256(text_content.encode("utf-8")).hexdigest()
        )
        assert text_doc["source_uri"] == expected_upload_uri
        assert "upload-notes.txt" not in text_doc["source_uri"]
        assert text_doc["tags"] == ["upload", "验收"]
        assert text_doc["version"] == 1
        assert text_doc["uploaded_by_id"] == founder["id"]
        assert (
            text_doc["checksum_sha256"] == hashlib.sha256(text_content.encode("utf-8")).hexdigest()
        )

        pdf_response = client.post(
            f"{API}/knowledge/docs/upload",
            headers=headers,
            files={"file": ("upload-report.pdf", _build_pdf(pdf_marker), "application/pdf")},
            data={"title": "PDF 上传报告", "source_uri": "doc://uploaded-pdf"},
        )
        assert pdf_response.status_code == 201, pdf_response.text
        pdf_doc = pdf_response.json()
        assert pdf_doc["title"] == "PDF 上传报告"
        assert pdf_doc["mime_type"] == "application/pdf"
        assert pdf_doc["source_uri"] == "doc://uploaded-pdf"
        assert pdf_marker in pdf_doc["content"]

        docx_response = client.post(
            f"{API}/knowledge/docs/upload",
            headers=headers,
            files={
                "file": (
                    "upload-docx.docx",
                    _build_docx(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"title": "DOCX 上传文档"},
        )
        assert docx_response.status_code == 201, docx_response.text
        docx_doc = docx_response.json()
        assert docx_doc["title"] == "DOCX 上传文档"
        assert docx_doc["mime_type"].endswith("wordprocessingml.document")
        assert docx_marker in docx_doc["content"]
        assert "列一 | 列二" in docx_doc["content"]

        for marker, doc_id in (
            (text_marker, text_doc["id"]),
            (pdf_marker, pdf_doc["id"]),
            (docx_marker, docx_doc["id"]),
        ):
            search = client.get(
                f"{API}/knowledge/search",
                headers=headers,
                params={"q": marker},
            )
            assert search.status_code == 200, search.text
            assert search.json()["total"] == 1
            assert search.json()["items"][0]["id"] == doc_id

        events = _audit_events(audit_info)
        upload_events = [
            event
            for event in events
            if event["action"] == "upload" and event["outcome"] == "success"
        ]
        assert len(upload_events) == 3
        assert {event["details"]["extractor"] for event in upload_events} == {  # type: ignore[index]
            "text-decoder",
            "pypdf",
            "python-docx",
        }
        assert {event["details"]["source_extension"] for event in upload_events} == {  # type: ignore[index]
            ".txt",
            ".pdf",
            ".docx",
        }
        messages = _audit_messages(audit_info)
        for forbidden in (
            "upload-notes.txt",
            "upload-report.pdf",
            "upload://sha256/",
            "doc://uploaded-pdf",
            text_marker,
            pdf_marker,
            docx_marker,
        ):
            assert forbidden not in messages


def test_upload_permissions_and_validation(
    client: TestClient,
    api_engine: Engine,
) -> None:
    founder, founder_headers = _bootstrap(client)
    member, member_headers = _create_member(
        client,
        founder_headers,
        email="knowledge-upload-member@example.com",
    )
    _other_member, other_headers = _create_member(
        client,
        founder_headers,
        email="knowledge-upload-other@example.com",
    )
    founder_project = _create_project(
        api_engine,
        "Upload Founder Project",
        str(founder["id"]),
    )
    member_project = _create_project(
        api_engine,
        "Upload Member Project",
        str(member["id"]),
    )
    marker = "AIC-KB-UPLOAD-PERM-20270101"
    upload_url = f"{API}/knowledge/docs/upload"

    def upload(
        headers: dict[str, str] | None,
        *,
        filename: str = "project-notes.txt",
        body: bytes = marker.encode(),
        fields: dict[str, object] | None = None,
    ):
        return client.post(
            upload_url,
            headers=headers,
            files={"file": (filename, body, "text/plain")},
            data=fields or {},
        )

    assert upload(None).status_code == 401
    with patch.object(knowledge_service.audit_logger, "info") as audit_info:
        denied_global = upload(
            member_headers,
            fields={"title": "越权全局上传"},
        )
        assert denied_global.status_code == 403
        denied_project = upload(
            member_headers,
            fields={"title": "越权项目上传", "project_id": founder_project},
        )
        assert denied_project.status_code == 403

        own = upload(
            member_headers,
            fields={
                "title": "成员自有项目上传",
                "project_id": member_project,
                "tags": ["upload", "成员"],
            },
        )
        assert own.status_code == 201, own.text
        own_doc = own.json()
        assert own_doc["project_id"] == member_project
        assert own_doc["tags"] == ["upload", "成员"]
        assert own_doc["content"] == marker

        assert (
            client.get(
                f"{API}/knowledge/docs/{own_doc['id']}",
                headers=other_headers,
            ).status_code
            == 403
        )
        other_search = client.get(
            f"{API}/knowledge/search",
            headers=other_headers,
            params={"q": marker},
        )
        assert other_search.status_code == 200
        assert other_search.json()["total"] == 0
        founder_search = client.get(
            f"{API}/knowledge/search",
            headers=founder_headers,
            params={"q": marker},
        )
        assert founder_search.status_code == 200
        assert founder_search.json()["total"] == 1

        global_response = upload(
            founder_headers,
            filename="global.txt",
            fields={"title": "创始人全局上传"},
        )
        assert global_response.status_code == 201, global_response.text

        assert (
            upload(
                founder_headers,
                filename="missing-project.txt",
                fields={"title": "缺失项目", "project_id": str(uuid4())},
            ).status_code
            == 404
        )
        assert (
            upload(
                founder_headers,
                filename="malware.exe",
                body=b"MZ",
                fields={"title": "不支持类型"},
            ).status_code
            == 415
        )
        assert (
            upload(
                founder_headers,
                filename="empty.txt",
                body=b"",
                fields={"title": "空文件"},
            ).status_code
            == 422
        )
        assert (
            upload(
                founder_headers,
                filename="binary.txt",
                body=b"\x00\x01\x02",
                fields={"title": "二进制文本"},
            ).status_code
            == 422
        )
        assert (
            upload(
                founder_headers,
                filename="whitespace-title.txt",
                fields={"title": "   "},
            ).status_code
            == 422
        )
        assert (
            upload(
                founder_headers,
                filename="invalid-tags.txt",
                fields={"title": "非法标签", "tags": [""]},
            ).status_code
            == 422
        )
        assert (
            upload(
                founder_headers,
                filename="credential-source.txt",
                fields={
                    "title": "凭据来源",
                    "source_uri": "https://user:pass@example.com/document",
                },
            ).status_code
            == 422
        )

        listed = client.get(f"{API}/knowledge/docs", headers=founder_headers)
        assert listed.status_code == 200
        assert listed.json()["total"] == 2

        events = _audit_events(audit_info)
        denied_reasons = {
            event["details"]["reason"]  # type: ignore[index]
            for event in events
            if event["outcome"] == "denied"
        }
        assert {
            "global_document_creation_requires_privileged_user",
            "project_access_denied",
        } <= denied_reasons
        failure_reasons = {
            event["details"]["reason"]  # type: ignore[index]
            for event in events
            if event["action"] == "upload" and event["outcome"] == "failure"
        }
        assert {"unsupported_file", "extraction_failed", "validation_error"} <= failure_reasons
        messages = _audit_messages(audit_info)
        assert marker not in messages
        assert "malware.exe" not in messages
