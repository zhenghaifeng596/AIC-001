"""T1 operating model for the AIC-001 technology and automation center.

This module is the machine-readable source of truth for the T1 organization,
service catalogue, service matrix, RACI and routing boundaries.  It does not
create roles, enable tools, change database structures or authorize execution.
"""

from __future__ import annotations

from typing import Any

from ai_company.services.organization import DEFAULT_DEPARTMENTS

TECHNOLOGY_CENTER_DEPARTMENT_CODE = "technology_automation"
TECHNOLOGY_CENTER_HEAD_SLUG = "head-technology-automation"
TECHNOLOGY_PLANNING_SPECIALIST_SLUG = "specialist-technology-planning"
AUTOMATION_ENGINEERING_SPECIALIST_SLUG = "specialist-automation-engineering"
TECH_SOFTWARE_ENGINEER_SLUG = "tech-software-engineer"
TECH_QA_ENGINEER_SLUG = "tech-qa-engineer"
QUALITY_REVIEW_SPECIALIST_SLUG = "specialist-quality-review"
GENERAL_MANAGER_SLUG = "ai-general-manager"

TECHNOLOGY_CENTER_MEMBER_SLUGS = (
    TECHNOLOGY_CENTER_HEAD_SLUG,
    TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
    AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
    TECH_SOFTWARE_ENGINEER_SLUG,
    TECH_QA_ENGINEER_SLUG,
)
TECHNOLOGY_CENTER_ROLE_COUNT = len(TECHNOLOGY_CENTER_MEMBER_SLUGS)
TECHNOLOGY_CENTER_POLICY_VERSION = "2027-01-02.t2"
T2_EXECUTION_ROLE_SLUGS = frozenset({TECH_SOFTWARE_ENGINEER_SLUG, TECH_QA_ENGINEER_SLUG})
T2_TOOL_NAMES_BY_ROLE = {
    TECH_SOFTWARE_ENGINEER_SLUG: (
        "repo.read",
        "repo.write",
        "tests.run",
        "git.status",
        "git.diff",
        "git.current_branch",
        "git.create_branch",
        "git.stage",
        "git.commit",
    ),
    TECH_QA_ENGINEER_SLUG: (
        "repo.read",
        "tests.run",
        "git.status",
        "git.diff",
        "git.current_branch",
    ),
}


def is_t2_execution_slug(slug: str) -> bool:
    return slug in T2_EXECUTION_ROLE_SLUGS


SERVICE_AVAILABLE_T1 = "AVAILABLE_T1_DESIGN_ONLY"
SERVICE_AVAILABLE_T2 = "AVAILABLE_T2_ISOLATED"
SERVICE_PLANNED = "PLANNED_NOT_AVAILABLE"
AUTOMATION_SERVICE_ID = "TC-SVC-02"
TECHNICAL_SOLUTION_SERVICE_ID = "TC-SVC-01"
IMPLEMENTATION_SERVICE_ID = "TC-SVC-03"
QA_SERVICE_ID = "TC-SVC-04"
T1_ACTIVE_TECHNOLOGY_SERVICE_IDS = (
    TECHNICAL_SOLUTION_SERVICE_ID,
    AUTOMATION_SERVICE_ID,
)
T2_ACTIVE_TECHNOLOGY_SERVICE_IDS = (IMPLEMENTATION_SERVICE_ID, QA_SERVICE_ID)

BUSINESS_DEPARTMENT_CODES = (
    "strategy",
    "market_research",
    "content_marketing",
    "sales_customer_service",
    "product_rd",
    "operations",
    "finance",
    "hr_admin",
)
_DEPARTMENT_NAMES = dict(DEFAULT_DEPARTMENTS)
BUSINESS_DEPARTMENTS = tuple(
    {"code": code, "name": _DEPARTMENT_NAMES[code]} for code in BUSINESS_DEPARTMENT_CODES
)

TECHNOLOGY_CENTER_ROLES = (
    {
        "slug": TECHNOLOGY_CENTER_HEAD_SLUG,
        "name": "技术部主管",
        "agent_type": "department_head",
        "t1_responsibility": (
            "技术中心责任主体：接收技术需求，确认输入与边界，组织技术方案/自动化设计，"
            "跟踪任务、质量审核与人工审批边界，并向需求发起人反馈结果。"
        ),
        "authority": (
            "T2 批准后，本中心服务仍由任务所有者通过现有专业执行入口触发绑定的专业角色；"
            "主管不能自主调用模型、工具、子进程或部署；不拥有数据库、权限、密钥或采购权限。"
        ),
        "not_allowed": (
            "不创建额外角色/部门/技术总监，不写入生产数据，不配置 n8n，不授予 AgentTool，"
            "不批准自身或他人的对外发布/付款，不绕过人工审批。"
        ),
    },
    {
        "slug": TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
        "name": "技术方案智能体",
        "agent_type": "specialist",
        "t1_responsibility": (
            "为技术需求形成结构化技术方案、数据与工具准备、实施步骤、风险和人工审批项；"
            "可承担技术可行性评审、技术架构草案和验证准备的设计。"
        ),
        "authority": "只输出技术方案/风险评估；不写代码、不运行、不部署、不采购。",
        "not_allowed": "不冒充软件开发、QA、SRE 或安全审计角色，不宣称已实施或已验证系统。",
    },
    {
        "slug": AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
        "name": "自动化工程智能体",
        "agent_type": "specialist",
        "t1_responsibility": (
            "设计自动化流程的触发器、步骤、审批关口、幂等、错误处理、重试与监控要求；"
            "形成可人工审阅的自动化设计。"
        ),
        "authority": "只输出自动化设计；不配置 n8n、不访问外部系统、不执行部署或通知。",
        "not_allowed": "不宣称已完成集成、执行或自动化运行，不绕过人工审批。",
    },
    {
        "slug": TECH_SOFTWARE_ENGINEER_SLUG,
        "name": "技术开发工程智能体",
        "agent_type": "specialist",
        "t2_responsibility": (
            "在批准的 TC-SVC-03 服务中，于 T2 隔离工作区进行代码实现和工程测试，"
            "调用经批准的代码/测试/Git 工具，按受控模型—工具循环形成实现结果。"
        ),
        "authority": (
            "仅在 T2 隔离环境、专用工作区、显式 AgentTool 授权和批准的受限分支中使用工具；"
            "模型调用由宿主受控服务发起，代码测试在隔离容器中执行。"
        ),
        "not_allowed": (
            "不 push/merge/部署，不修改生产数据/数据库/认证/HBA，不读取密钥或 .env，"
            "不访问未批准网络，不写入 main，不自我 QA，不代替人工审批。"
        ),
    },
    {
        "slug": TECH_QA_ENGINEER_SLUG,
        "name": "技术质量验证智能体",
        "agent_type": "specialist",
        "t2_responsibility": (
            "在批准的 TC-SVC-04 服务中独立读取代码、运行测试和检查结果，"
            "出具技术 QA 结论；不修改产品代码，不自我批准。"
        ),
        "authority": (
            "仅在 T2 隔离环境、专用工作区与显式 AgentTool 授权下使用代码读取/测试/Git 只读工具；"
            "代码测试在隔离容器中执行。"
        ),
        "not_allowed": (
            "不写代码/不提交/不 push/不部署，不访问生产数据/数据库/密钥/未批准网络，"
            "不代替人工审批，不声称测试未实际通过的结果为 pass。"
        ),
    },
)

TECHNOLOGY_RESPONSIBILITIES = (
    {
        "id": "TC-C01",
        "name": "AI 系统研发与维护",
        "t1_status": "DESIGN_ONLY",
        "t1_scope": "技术方案、架构候选、实现准备与验证设计；不编写或运行代码、不部署。",
        "active_service_ids": (
            TECHNICAL_SOLUTION_SERVICE_ID,
            IMPLEMENTATION_SERVICE_ID,
        ),
        "future_roles": ("tech-software-engineer（T2，TC-APR-01 已批准）",),
        "target_stage": "T2",
    },
    {
        "id": "TC-C02",
        "name": "自动化工作流建设",
        "t1_status": "DESIGN_ONLY",
        "t1_scope": "自动化流程设计、审批关口、幂等与错误处理；不配置 n8n、不执行外部系统。",
        "active_service_ids": (AUTOMATION_SERVICE_ID,),
        "future_roles": ("自动化执行/集成能力（T3 条件性申请，未获批）",),
        "target_stage": "T3",
    },
    {
        "id": "TC-C03",
        "name": "智能体技术管理",
        "t1_status": "DESIGN_ONLY",
        "t1_scope": (
            "智能体/模型/任务运行治理的分析与方案；不创建、修改或停用智能体，不改模型与工具授权。"
        ),
        "active_service_ids": (TECHNICAL_SOLUTION_SERVICE_ID,),
        "future_roles": ("复用现有主管和技术方案角色；不新增技术总监",),
        "target_stage": "T1/T2 设计，执行另行批准",
    },
    {
        "id": "TC-C04",
        "name": "基础设施与部署运维",
        "t1_status": "DESIGN_ONLY",
        "t1_scope": (
            "本地/云环境、部署、监控、备份恢复的方案与差距评估；不部署、不启停服务、不改网络。"
        ),
        "active_service_ids": (TECHNICAL_SOLUTION_SERVICE_ID,),
        "future_roles": ("tech-platform-operations（T3 条件性建议，未创建、未获批）",),
        "target_stage": "T3",
    },
    {
        "id": "TC-C05",
        "name": "技术集成与工具管理",
        "t1_status": "DESIGN_ONLY",
        "t1_scope": (
            "工具/API/平台集成的方案与风险边界；不配置外部平台、不授予 AgentTool、不读取凭证。"
        ),
        "active_service_ids": (TECHNICAL_SOLUTION_SERVICE_ID, AUTOMATION_SERVICE_ID),
        "future_roles": ("集成/自动化执行能力（T3 条件性申请，未获批）",),
        "target_stage": "T3",
    },
    {
        "id": "TC-C06",
        "name": "技术安全与质量保障",
        "t1_status": "DESIGN_ONLY",
        "t1_scope": (
            "技术安全/质量方案、风险与人工审批项；通用质量审核不等于独立技术 QA，"
            "技术上不运行代码或工具。"
        ),
        "active_service_ids": (TECHNICAL_SOLUTION_SERVICE_ID, QA_SERVICE_ID),
        "future_roles": ("tech-qa-engineer（T2，TC-APR-01 已批准）；独立技术安全角色另行申请",),
        "target_stage": "T2/T3",
    },
)

ACTIVE_TECHNOLOGY_SERVICES = (
    {
        "service_id": TECHNICAL_SOLUTION_SERVICE_ID,
        "name": "技术方案设计",
        "status": SERVICE_AVAILABLE_T1,
        "target_stage": "T1",
        "owner_agent_slug": TECHNOLOGY_CENTER_HEAD_SLUG,
        "executor_specialist_slug": TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
        "output_type": "technical_plan",
        "accepts": (
            "公司内部技术方案、技术可行性、技术架构/验证准备、工具和自动化可行性设计需求。"
        ),
        "required_inputs": (
            "任务目标与背景",
            "已知约束、范围与非范围",
            "现有系统/数据/工具环境说明",
            "期望交付物与验收关注点",
            "已知敏感性、合规或人工审批要求",
        ),
        "deliverables": (
            "技术目标与约束",
            "方案组件及依赖",
            "数据与工具准备（含人工审批项）",
            "实施步骤与验证准备",
            "风险、假设、限制与后续人工决策点",
        ),
        "boundaries": (
            "不编写或运行代码",
            "不配置或调用工具、子进程、数据库或外部系统",
            "不部署、不采购、不承诺外部效果",
            "不代替独立技术 QA、安全审计或人工批准",
        ),
    },
    {
        "service_id": AUTOMATION_SERVICE_ID,
        "name": "自动化流程设计",
        "status": SERVICE_AVAILABLE_T1,
        "target_stage": "T1",
        "owner_agent_slug": TECHNOLOGY_CENTER_HEAD_SLUG,
        "executor_specialist_slug": AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
        "output_type": "automation_design",
        "accepts": ("公司内部业务流程自动化、审批关口、触发器、幂等和失败处理的设计需求。"),
        "required_inputs": (
            "流程目标与触发条件",
            "参与角色与审批关口",
            "输入/输出与依赖系统（无需提供凭证）",
            "失败/重试/幂等要求",
            "范围与非范围",
        ),
        "deliverables": (
            "流程名称与触发器",
            "有序步骤与输入/输出",
            "审批关口",
            "重试/超时/错误处理",
            "护栏、假设、限制与下一步",
        ),
        "boundaries": (
            "不配置 n8n",
            "不调用外部 API 或业务系统",
            "不发送消息、不写入业务系统",
            "不执行部署或声称流程已上线",
        ),
    },
    {
        "service_id": IMPLEMENTATION_SERVICE_ID,
        "name": "软件实现与维护",
        "status": SERVICE_AVAILABLE_T2,
        "target_stage": "T2",
        "owner_agent_slug": TECHNOLOGY_CENTER_HEAD_SLUG,
        "executor_specialist_slug": TECH_SOFTWARE_ENGINEER_SLUG,
        "output_type": "technology_implementation_result",
        "requires_qa_service_id": QA_SERVICE_ID,
        "accepts": "在 T2 隔离环境内，对小型临时代码库进行批准范围内的实现、测试和修复。",
        "required_inputs": (
            "明确的实现目标与验收条件",
            "允许修改的路径/分支",
            "现有代码与测试入口",
            "不得触碰的生产/敏感数据边界",
            "T2 沙箱与预算限制",
        ),
        "deliverables": (
            "实际代码/测试变更记录",
            "真实测试运行结果",
            "实现说明、限制与后续动作",
            "TaskLog/ToolExecution/ModelUsage 审计",
        ),
        "boundaries": (
            "仅在 T2 专用工作区/批准分支和显式 AgentTool 授权内使用 9 个既有安全工具",
            "代码测试仅在隔离容器执行，网络默认禁用",
            "不 push/merge/部署，不写生产数据库/密钥/.env",
            "不自我 QA、不自我批准，必须由独立 QA 验证",
        ),
    },
    {
        "service_id": QA_SERVICE_ID,
        "name": "独立技术测试与质量验证",
        "status": SERVICE_AVAILABLE_T2,
        "target_stage": "T2",
        "owner_agent_slug": TECHNOLOGY_CENTER_HEAD_SLUG,
        "executor_specialist_slug": TECH_QA_ENGINEER_SLUG,
        "output_type": "technology_qa_result",
        "accepts": "对 T2 技术实现结果进行独立读取、测试运行和技术 QA。",
        "required_inputs": (
            "待验证的实现任务/Output",
            "测试范围与验收条件",
            "只读代码/测试/Git 状态权限",
            "T2 隔离沙箱与预算限制",
        ),
        "deliverables": (
            "独立 QA 结论（pass/fail）",
            "实际测试检查与结果",
            "阻断问题、限制和证据",
        ),
        "boundaries": (
            "只读代码、运行测试、读取 Git 状态/差异；不改代码、不暂存/提交",
            "不读取密钥/.env，不访问生产数据或未批准网络",
            "不自我批准、不代替人工审批",
            "不得把测试未实际通过的结果写为 pass",
        ),
    },
)

PLANNED_TECHNOLOGY_SERVICES = (
    {
        "service_id": "TC-SVC-05",
        "name": "平台运行与运维",
        "status": SERVICE_PLANNED,
        "target_stage": "T3",
        "blocking_approvals": ("TC-APR-06", "TC-APR-07"),
        "note": "平台运维角色、部署、监控、备份恢复和生产权限均未授权。",
    },
    {
        "service_id": "TC-SVC-06",
        "name": "技术集成与自动化实施",
        "status": SERVICE_PLANNED,
        "target_stage": "T3",
        "blocking_approvals": ("TC-APR-06", "TC-APR-07"),
        "note": "真实 n8n 配置、外部 API 集成、凭证和出网能力未授权。",
    },
    {
        "service_id": "TC-SVC-07",
        "name": "技术安全评估",
        "status": SERVICE_PLANNED,
        "target_stage": "T3",
        "blocking_approvals": ("TC-APR-06", "TC-APR-07"),
        "note": "独立技术安全角色与安全运行能力未授权；T1 只做设计性风险识別。",
    },
)

TECHNOLOGY_SERVICE_CATALOG = ACTIVE_TECHNOLOGY_SERVICES + PLANNED_TECHNOLOGY_SERVICES
ACTIVE_TECHNOLOGY_SERVICE_IDS = tuple(
    service["service_id"] for service in ACTIVE_TECHNOLOGY_SERVICES
)
_SERVICE_BY_ID = {service["service_id"]: service for service in TECHNOLOGY_SERVICE_CATALOG}


def get_technology_service(
    service_id: str, *, active_only: bool = True, include_t2: bool = True
) -> dict[str, Any]:
    service = _SERVICE_BY_ID.get(service_id)
    if service is None:
        raise ValueError(f"未知技术服务: {service_id}")
    if active_only:
        available_statuses = {SERVICE_AVAILABLE_T1}
        if include_t2:
            available_statuses.add(SERVICE_AVAILABLE_T2)
        if service["status"] not in available_statuses:
            raise ValueError(f"技术服务当前不可用: {service_id}")
    return service


def validate_technology_service_assignment(
    department_code: str, service_id: str | None, *, include_t2: bool = True
) -> dict[str, Any] | None:
    """Validate how a planned subtask binds to the active technology service catalogue."""

    if department_code != TECHNOLOGY_CENTER_DEPARTMENT_CODE:
        if service_id is not None:
            raise ValueError("仅 technology_automation 子任务可以填写 technology_service_id")
        return None
    if service_id is None:
        raise ValueError("technology_automation 子任务必须填写 technology_service_id")
    return get_technology_service(service_id, active_only=True, include_t2=include_t2)


def manager_planning_context(*, include_t2: bool = True) -> dict[str, Any]:
    """Return the compact catalogue that the AI general manager may use when planning."""

    services = [
        service
        for service in ACTIVE_TECHNOLOGY_SERVICES
        if include_t2 or service["status"] != SERVICE_AVAILABLE_T2
    ]
    return {
        "catalog_version": TECHNOLOGY_CENTER_POLICY_VERSION,
        "department_code": TECHNOLOGY_CENTER_DEPARTMENT_CODE,
        "service_owner": TECHNOLOGY_CENTER_HEAD_SLUG,
        "routing_rules": (
            "仅当任务确属技术服务目录时分配给技术中心；该部门子任务必须包含 technology_service_id，"
            "且只能选择下列 available_services；其他部门子任务不得包含该字段。"
            "涉及代码实现的任务应同时规划独立的 TC-SVC-04 技术 QA 子任务；"
            "TC-SVC-03/04 仅在 T2 本地隔离环境、批准角色与安全边界内可用。"
            "不得把 n8n 配置、部署、生产数据库/权限/密钥、采购、对外发布或 T3/T4 服务"
            "分配给当前技术中心。"
        ),
        "available_services": [
            {
                "service_id": service["service_id"],
                "name": service["name"],
                "output_type": service["output_type"],
                "executor_specialist_slug": service["executor_specialist_slug"],
                "scope": service["deliverables"],
                "not_included": service["boundaries"],
                "requires_qa_service_id": service.get("requires_qa_service_id"),
            }
            for service in services
        ],
    }


RACI_ROLES = (
    {
        "role_id": "requester",
        "name": "需求发起人/任务所有者（人类用户）",
        "kind": "human",
        "scope": "提交技术需求、补充输入，并在 T1 现有入口触发专业执行。",
    },
    {
        "role_id": "ai_general_manager",
        "name": "AI 总经理",
        "kind": "agent",
        "agent_slug": GENERAL_MANAGER_SLUG,
        "scope": "公司级任务理解、规划、汇总和向技术中心分配子任务；不代替技术专业执行。",
    },
    {
        "role_id": "technology_center_head",
        "name": "技术中心主管",
        "kind": "agent",
        "agent_slug": TECHNOLOGY_CENTER_HEAD_SLUG,
        "scope": "技术中心责任主体、需求受理、服务边界、技术交付与服务协调。",
    },
    {
        "role_id": "technology_planning_specialist",
        "name": "技术方案智能体",
        "kind": "agent",
        "agent_slug": TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
        "scope": "技术方案、评估、架构/验证设计；不执行实现。",
    },
    {
        "role_id": "automation_engineering_specialist",
        "name": "自动化工程智能体",
        "kind": "agent",
        "agent_slug": AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
        "scope": "自动化流程设计；不配置或执行流程。",
    },
    {
        "role_id": "technology_software_engineer",
        "name": "技术开发工程智能体",
        "kind": "agent",
        "agent_slug": TECH_SOFTWARE_ENGINEER_SLUG,
        "scope": "T2 服务绑定代码实现与工程测试；仅在隔离工作区/批准工具/容器内执行。",
    },
    {
        "role_id": "technology_qa_engineer",
        "name": "技术质量验证智能体",
        "kind": "agent",
        "agent_slug": TECH_QA_ENGINEER_SLUG,
        "scope": "T2 独立技术读取、测试与 QA；不修改代码、不自我批准。",
    },
    {
        "role_id": "quality_review_specialist",
        "name": "质量审核智能体",
        "kind": "agent",
        "agent_slug": QUALITY_REVIEW_SPECIALIST_SLUG,
        "scope": "对已汇总结果做通用质量审核并置 awaiting_approval；不是技术 QA，也不是人工审批。",
    },
    {
        "role_id": "human_approver",
        "name": "创始人/获授权人工审批人",
        "kind": "human",
        "scope": "批准或拒绝受保护操作；当前没有通用人工审批 API，T2 另行设计实现。",
    },
    {
        "role_id": "platform_operator",
        "name": "平台操作者（创始人/管理员）",
        "kind": "human",
        "scope": "在专项批准后执行数据库、工具授权、部署、认证和密钥操作；T1 不执行这些操作。",
    },
)
RACI_ROLE_IDS = tuple(role["role_id"] for role in RACI_ROLES)
RACI_VALID_LETTERS = frozenset({"R", "A", "C", "I", "AR"})


def _raci(
    activity_id: str,
    name: str,
    availability: str,
    *,
    accountable: str,
    responsible: tuple[str, ...],
    consulted: tuple[str, ...] = (),
    informed: tuple[str, ...] = (),
) -> dict[str, Any]:
    assignments: dict[str, str] = {}
    for role in responsible:
        assignments[role] = "R"
    for role in consulted:
        if role in assignments:
            raise ValueError(f"RACI role appears twice in {activity_id}: {role}")
        assignments[role] = "C"
    for role in informed:
        if role in assignments:
            raise ValueError(f"RACI role appears twice in {activity_id}: {role}")
        assignments[role] = "I"
    if accountable in assignments:
        if assignments[accountable] != "R":
            raise ValueError(f"accountable role has C/I in {activity_id}: {accountable}")
        assignments[accountable] = "AR"
    else:
        assignments[accountable] = "A"
    unknown = set(assignments) - set(RACI_ROLE_IDS)
    if unknown:
        raise ValueError(f"unknown RACI roles in {activity_id}: {sorted(unknown)}")
    return {
        "activity_id": activity_id,
        "name": name,
        "availability": availability,
        "assignments": assignments,
    }


RACI_RESPONSIBILITIES = (
    _raci(
        "TC-P01",
        "技术需求登记与任务输入",
        "T1_OPERATING",
        accountable="requester",
        responsible=("requester",),
        consulted=("ai_general_manager",),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-P02",
        "公司级技术需求分析与规划",
        "T1_OPERATING",
        accountable="ai_general_manager",
        responsible=("ai_general_manager",),
        consulted=("technology_center_head",),
        informed=("requester", "quality_review_specialist"),
    ),
    _raci(
        "TC-P03",
        "技术中心需求受理与任务负责人接收",
        "T1_OPERATING",
        accountable="technology_center_head",
        responsible=("technology_center_head",),
        consulted=("ai_general_manager",),
        informed=("requester", "quality_review_specialist"),
    ),
    _raci(
        "TC-P04",
        "技术方案设计",
        "T1_OPERATING",
        accountable="technology_center_head",
        responsible=("technology_planning_specialist",),
        consulted=("ai_general_manager", "requester"),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-P05",
        "自动化流程设计（如适用）",
        "T1_OPERATING",
        accountable="technology_center_head",
        responsible=("automation_engineering_specialist",),
        consulted=(
            "technology_planning_specialist",
            "ai_general_manager",
            "requester",
        ),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-P06",
        "专业执行角色触发（现有任务所有者入口）",
        "T1_PARTIAL",
        accountable="requester",
        responsible=("requester",),
        consulted=("technology_center_head",),
        informed=("ai_general_manager", "quality_review_specialist"),
    ),
    _raci(
        "TC-P07",
        "通用质量审核",
        "T1_OPERATING",
        accountable="quality_review_specialist",
        responsible=("quality_review_specialist",),
        consulted=("technology_center_head", "ai_general_manager", "requester"),
        informed=("human_approver",),
    ),
    _raci(
        "TC-P08",
        "人工审批（批准/拒绝/撤回/超时）",
        "T1_DESIGN_ONLY",
        accountable="human_approver",
        responsible=("human_approver",),
        consulted=(
            "quality_review_specialist",
            "technology_center_head",
            "ai_general_manager",
        ),
        informed=("requester",),
    ),
    _raci(
        "TC-P09",
        "结果反馈、交付确认与归档",
        "T1_PARTIAL",
        accountable="technology_center_head",
        responsible=("technology_center_head", "ai_general_manager"),
        consulted=("requester", "quality_review_specialist"),
        informed=("human_approver",),
    ),
    _raci(
        "TC-P10",
        "工具工作区与 AgentTool 授权",
        "NOT_IN_T1",
        accountable="human_approver",
        responsible=("platform_operator",),
        consulted=("technology_center_head", "requester"),
        informed=("ai_general_manager", "quality_review_specialist"),
    ),
    _raci(
        "TC-P11",
        "生产/数据库/认证/密钥/付费资源变更",
        "NOT_IN_T1",
        accountable="human_approver",
        responsible=("platform_operator",),
        consulted=("technology_center_head",),
        informed=("ai_general_manager", "requester", "quality_review_specialist"),
    ),
    _raci(
        "TC-P12",
        "技术审计复核与权限治理",
        "T1_DESIGN_ONLY",
        accountable="human_approver",
        responsible=("platform_operator",),
        consulted=("technology_center_head", "quality_review_specialist"),
        informed=("ai_general_manager",),
    ),
    _raci(
        "TC-P13",
        "受控技术实现与工程测试（T2 隔离）",
        "T2_OPERATING",
        accountable="technology_center_head",
        responsible=("technology_software_engineer",),
        consulted=("technology_planning_specialist",),
        informed=("ai_general_manager", "quality_review_specialist"),
    ),
    _raci(
        "TC-P14",
        "独立技术 QA 验证（T2 隔离）",
        "T2_OPERATING",
        accountable="technology_qa_engineer",
        responsible=("technology_qa_engineer",),
        consulted=("quality_review_specialist",),
        informed=("requester", "ai_general_manager"),
    ),
)

RACI_RESPONSIBILITY_CAPABILITIES = (
    _raci(
        "TC-C01",
        "AI 系统研发与维护（T1 设计＋T2 隔离实现）",
        "T2_OPERATING",
        accountable="technology_center_head",
        responsible=("technology_planning_specialist", "technology_software_engineer"),
        consulted=("ai_general_manager",),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-C02",
        "自动化工作流建设（T1 设计）",
        "T1_DESIGN_ONLY",
        accountable="technology_center_head",
        responsible=("automation_engineering_specialist",),
        consulted=("technology_planning_specialist", "ai_general_manager"),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-C03",
        "智能体技术管理（T1 设计）",
        "T1_DESIGN_ONLY",
        accountable="technology_center_head",
        responsible=("technology_planning_specialist",),
        consulted=("ai_general_manager",),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-C04",
        "基础设施与部署运维（T1 设计）",
        "T1_DESIGN_ONLY",
        accountable="technology_center_head",
        responsible=("technology_planning_specialist",),
        consulted=("ai_general_manager",),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-C05",
        "技术集成与工具管理（T1 设计）",
        "T1_DESIGN_ONLY",
        accountable="technology_center_head",
        responsible=("technology_planning_specialist", "automation_engineering_specialist"),
        consulted=("ai_general_manager",),
        informed=("quality_review_specialist",),
    ),
    _raci(
        "TC-C06",
        "技术安全与质量保障（T1 设计＋T2 独立 QA）",
        "T2_OPERATING",
        accountable="technology_center_head",
        responsible=("technology_planning_specialist", "technology_qa_engineer"),
        consulted=("quality_review_specialist", "ai_general_manager"),
        informed=("human_approver",),
    ),
)

RACI_MATRIX = RACI_RESPONSIBILITIES + RACI_RESPONSIBILITY_CAPABILITIES

TECHNOLOGY_SERVICE_FLOW = (
    {
        "stage_code": "RECEIVED",
        "name": "需求接收",
        "t1_availability": "T1_OPERATING",
        "existing_structure": "Task(pending)+TaskLog（创建任务即写入初始日志）",
        "t1_gap": "无独立技术需求表单；任务描述/input_data 必须包含范围、约束和验收输入。",
    },
    {
        "stage_code": "ANALYZED",
        "name": "需求分析与公司级规划",
        "t1_availability": "T1_OPERATING",
        "existing_structure": "AI 总经理 manager plan；Task analyzing→assigned；子任务 TaskLog",
        "t1_gap": "技术中心服务目录已进入规划提示；真实模型遵循性待 T2 验证。",
    },
    {
        "stage_code": "TECHNICAL_SOLUTION",
        "name": "技术方案设计",
        "t1_availability": "T1_OPERATING",
        "existing_structure": "specialist-technology-planning→technical_plan Output",
        "t1_gap": "由任务所有者通过现有执行入口触发，不是技术中心自主执行。",
    },
    {
        "stage_code": "AUTOMATION_DESIGN",
        "name": "自动化流程设计（如适用）",
        "t1_availability": "T1_OPERATING",
        "existing_structure": "specialist-automation-engineering→automation_design Output",
        "t1_gap": "需作为独立子任务/任务执行；当前无自动编排循环。",
    },
    {
        "stage_code": "ASSIGNED",
        "name": "任务分配与执行角色绑定",
        "t1_availability": "T1_PARTIAL",
        "existing_structure": (
            "manager plan 将技术中心子任务分配给部门主管；服务义务绑定执行 specialist"
        ),
        "t1_gap": "内部自主分派/任务所有者之外的触发 API 未实现；属于 T2 专项范围。",
    },
    {
        "stage_code": "QUALITY_REVIEW",
        "name": "质量检查",
        "t1_availability": "T1_OPERATING",
        "existing_structure": "AI 总经理 summary；质量审核 pass→awaiting_approval",
        "t1_gap": "质量审核是通用结构化质量审核，不是技术 QA、独立代码测试或安全审计。",
    },
    {
        "stage_code": "AWAITING_HUMAN_APPROVAL",
        "name": "人工审批边界",
        "t1_availability": "T1_DESIGN_ONLY",
        "existing_structure": "TaskStatus.awaiting_approval；Approval 模型（当前无生命周期 API）",
        "t1_gap": "尚未实现最小审批 API、批准/拒绝/撤回/超时和审批—执行联动；T1 仅提交设计。",
    },
    {
        "stage_code": "FEEDBACK",
        "name": "结果反馈与归档",
        "t1_availability": "T1_PARTIAL",
        "existing_structure": "Task.result_summary、Output、TaskLog、manager summary 可读",
        "t1_gap": "无独立通知/回执/验收签收；当前依靠任务所有者/创始人读取与人工反馈。",
    },
)

_BUSINESS_EXAMPLES = {
    "strategy": {
        "TC-C01": "技术战略与系统演进方案（仅设计）",
        "TC-C02": "管理层审批与经营分析流程自动化设计",
        "TC-C03": "智能体/模型治理与运行边界方案",
        "TC-C04": "技术路线与基础设施规划评估",
        "TC-C05": "工具/API 与平台集成可行性与边界",
        "TC-C06": "技术风险、合规与安全控制方案",
    },
    "market_research": {
        "TC-C01": "调研数据处理与研究工作台技术方案",
        "TC-C02": "调研任务分派、清洗与审批流程设计",
        "TC-C03": "调研智能体/模型使用与知识引用治理方案",
        "TC-C04": "调研数据环境、存储与备份方案",
        "TC-C05": "调研工具/API 与数据源集成评估",
        "TC-C06": "调研数据隐私、引用与质量风险方案",
    },
    "content_marketing": {
        "TC-C01": "内容生产与审核系统技术方案",
        "TC-C02": "内容生产、审核与发布闸口自动化设计",
        "TC-C03": "内容智能体/模型与输出边界治理方案",
        "TC-C04": "内容存储、渲染与运行环境规划",
        "TC-C05": "内容平台/媒体 API 集成可行性与边界",
        "TC-C06": "内容合规、版权与安全性评审方案",
    },
    "sales_customer_service": {
        "TC-C01": "销售/客服系统技术方案",
        "TC-C02": "线索、商机、工单与升级流程自动化设计",
        "TC-C03": "客服智能体/模型使用与人工转接治理方案",
        "TC-C04": "客服运行、监控与备份方案",
        "TC-C05": "CRM/消息/工单平台集成评估（不接凭证）",
        "TC-C06": "客户数据权限、审计与安全评审方案",
    },
    "product_rd": {
        "TC-C01": "产品技术架构与实现准备方案",
        "TC-C02": "需求、评审、测试与发布流程自动化设计",
        "TC-C03": "研发智能体/工具使用与治理方案",
        "TC-C04": "开发/测试环境、监控与备份规划",
        "TC-C05": "研发工具链/API 集成评估",
        "TC-C06": "研发安全、质量门禁与技术 QA 设计",
    },
    "operations": {
        "TC-C01": "运营系统与数据流技术方案",
        "TC-C02": "运营报表、审批与异常处理自动化设计",
        "TC-C03": "运营智能体/模型使用方案",
        "TC-C04": "运营基础设施、监控与连续性方案",
        "TC-C05": "运营数据/API/平台集成评估",
        "TC-C06": "运营权限、审计与稳定性风险评审",
    },
    "finance": {
        "TC-C01": "财务分析与核算支持工具技术方案",
        "TC-C02": "对账、报表与审批流程自动化设计",
        "TC-C03": "财务智能体/模型使用与数据隔离治理方案",
        "TC-C04": "财务数据环境、备份与恢复方案",
        "TC-C05": "财务系统/API 集成可行性与边界",
        "TC-C06": "财务数据权限、审计与合规评审方案",
    },
    "hr_admin": {
        "TC-C01": "人事/行政系统技术方案",
        "TC-C02": "入职、假勤、审批与通知流程自动化设计",
        "TC-C03": "人事智能体/模型使用与隐私治理方案",
        "TC-C04": "人事数据环境、监控与备份方案",
        "TC-C05": "人事系统/API 集成可行性与边界",
        "TC-C06": "人事数据隐私、权限与审计评审方案",
    },
}

BUSINESS_SERVICE_MATRIX = tuple(
    {
        "department_code": department["code"],
        "department_name": department["name"],
        "cells": tuple(
            {
                "responsibility_id": responsibility["id"],
                "responsibility_name": responsibility["name"],
                "t1_scope": responsibility["t1_scope"],
                "active_service_ids": responsibility["active_service_ids"],
                "t1_example": _BUSINESS_EXAMPLES[department["code"]][responsibility["id"]],
            }
            for responsibility in TECHNOLOGY_RESPONSIBILITIES
        ),
    }
    for department in BUSINESS_DEPARTMENTS
)

T2_STILL_PROHIBITED_ACTIONS = (
    "新增 T3/T4 条件角色、技术总监、平台运维/安全角色或额外部门",
    "生产/云基础设施、既有生产服务启停、生产部署或外部系统操作",
    "数据库结构/权限/认证/HBA 修改或生产迁移",
    "读取、打印、提交、删除、轮换或转移密钥/凭证",
    "真实 n8n 工作流配置/执行、对外发布、新增付费服务",
    "工具绕过 ToolGateway、任意 shell/网络、Docker Socket 或未授权网络访问",
    "自动 push/merge、写 main/未授权分支或修改仓库可见性/访问/分支保护",
    "恢复 S5 或恢复、关闭、删除原持续自动任务",
)
# Backward-compatible name for callers that still import the T1 symbol. Its
# contents now reflect what remains prohibited after the T2 special approvals.
T1_NOT_AUTHORIZED_ACTIONS = T2_STILL_PROHIBITED_ACTIONS


def validate_technology_center_policy() -> None:
    """Fail closed if the machine-readable T1/T2 policy becomes inconsistent."""

    if len(BUSINESS_DEPARTMENTS) != 8:
        raise ValueError("T1 service matrix must cover eight business departments")
    if len(TECHNOLOGY_CENTER_MEMBER_SLUGS) != 5:
        raise ValueError("T2 technology center must have exactly the five approved roles")
    if tuple(service["service_id"] for service in ACTIVE_TECHNOLOGY_SERVICES) != (
        TECHNICAL_SOLUTION_SERVICE_ID,
        AUTOMATION_SERVICE_ID,
        IMPLEMENTATION_SERVICE_ID,
        QA_SERVICE_ID,
    ):
        raise ValueError("T2 must expose exactly the four active services")
    if tuple(item["service_id"] for item in PLANNED_TECHNOLOGY_SERVICES) != (
        "TC-SVC-05",
        "TC-SVC-06",
        "TC-SVC-07",
    ):
        raise ValueError("T3 service catalogue changed unexpectedly")
    if len(ACTIVE_TECHNOLOGY_SERVICE_IDS) != len(set(ACTIVE_TECHNOLOGY_SERVICE_IDS)):
        raise ValueError("duplicate active service id")
    if len(_SERVICE_BY_ID) != len(TECHNOLOGY_SERVICE_CATALOG):
        raise ValueError("duplicate technology service id")
    for service in ACTIVE_TECHNOLOGY_SERVICES:
        if service["status"] not in {SERVICE_AVAILABLE_T1, SERVICE_AVAILABLE_T2}:
            raise ValueError("active service has wrong status")
        if service["owner_agent_slug"] not in TECHNOLOGY_CENTER_MEMBER_SLUGS:
            raise ValueError("active service owner is not a technology center member")
        if service["executor_specialist_slug"] not in TECHNOLOGY_CENTER_MEMBER_SLUGS:
            raise ValueError("active service executor is not a technology center member")
    expected_executors = {
        TECHNICAL_SOLUTION_SERVICE_ID: TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
        AUTOMATION_SERVICE_ID: AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
        IMPLEMENTATION_SERVICE_ID: TECH_SOFTWARE_ENGINEER_SLUG,
        QA_SERVICE_ID: TECH_QA_ENGINEER_SLUG,
    }
    for service in ACTIVE_TECHNOLOGY_SERVICES:
        if service["executor_specialist_slug"] != expected_executors[service["service_id"]]:
            raise ValueError("active service executor does not match the approved role")
    if len(TECHNOLOGY_RESPONSIBILITIES) != 6:
        raise ValueError("T1 must cover exactly six technology responsibilities")
    responsibility_ids = {item["id"] for item in TECHNOLOGY_RESPONSIBILITIES}
    if len(responsibility_ids) != 6:
        raise ValueError("duplicate responsibility id")
    for responsibility in TECHNOLOGY_RESPONSIBILITIES:
        for service_id in responsibility["active_service_ids"]:
            if service_id not in ACTIVE_TECHNOLOGY_SERVICE_IDS:
                raise ValueError("responsibility references an inactive service")
    if len(RACI_ROLE_IDS) != len(set(RACI_ROLE_IDS)):
        raise ValueError("duplicate RACI role id")
    if len({role["role_id"] for role in RACI_ROLES}) != len(RACI_ROLES):
        raise ValueError("duplicate RACI role")
    if len({item["activity_id"] for item in RACI_MATRIX}) != len(RACI_MATRIX):
        raise ValueError("duplicate RACI activity id")
    for item in RACI_MATRIX:
        assignments = item["assignments"]
        if set(assignments) - set(RACI_ROLE_IDS):
            raise ValueError(f"unknown role in RACI activity {item['activity_id']}")
        if not set(assignments.values()) <= RACI_VALID_LETTERS:
            raise ValueError(f"invalid RACI letter in {item['activity_id']}")
        if sum(1 for value in assignments.values() if "A" in value) != 1:
            raise ValueError(f"RACI activity {item['activity_id']} needs exactly one A")
        if not any("R" in value for value in assignments.values()):
            raise ValueError(f"RACI activity {item['activity_id']} needs at least one R")
    if {item["activity_id"] for item in RACI_RESPONSIBILITY_CAPABILITIES} != responsibility_ids:
        raise ValueError("RACI capability coverage does not match six responsibilities")
    if len(BUSINESS_SERVICE_MATRIX) != 8:
        raise ValueError("T1 service matrix must have eight departments")
    for department in BUSINESS_SERVICE_MATRIX:
        cells = department["cells"]
        if len(cells) != 6 or {cell["responsibility_id"] for cell in cells} != responsibility_ids:
            raise ValueError(f"department matrix incomplete: {department['department_code']}")
        for cell in cells:
            if not set(cell["active_service_ids"]) <= set(ACTIVE_TECHNOLOGY_SERVICE_IDS):
                raise ValueError("department matrix references inactive service")
    expected_stages = (
        "RECEIVED",
        "ANALYZED",
        "TECHNICAL_SOLUTION",
        "AUTOMATION_DESIGN",
        "ASSIGNED",
        "QUALITY_REVIEW",
        "AWAITING_HUMAN_APPROVAL",
        "FEEDBACK",
    )
    if tuple(item["stage_code"] for item in TECHNOLOGY_SERVICE_FLOW) != expected_stages:
        raise ValueError("service flow stages do not match the T1 process design")


validate_technology_center_policy()
