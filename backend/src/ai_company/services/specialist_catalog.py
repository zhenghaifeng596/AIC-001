from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel

from ai_company.schemas.specialists import (
    AutomationDesignResult,
    ContentPlanResult,
    CopywritingResult,
    ImageVideoResult,
    MarketResearchResult,
    QualityReviewResult,
    TechnologyImplementationResult,
    TechnologyPlanResult,
    TechnologyQaResult,
)


@dataclass(frozen=True, slots=True)
class SpecialistDefinition:
    slug: str
    name: str
    kind: str
    department_code: str
    agent_type: str
    output_type: str
    description: str
    guidance: str
    output_model: type[BaseModel]

    @property
    def is_task_executor(self) -> bool:
        return self.kind != "quality_review"


SPECIALIST_DEFINITIONS: tuple[SpecialistDefinition, ...] = (
    SpecialistDefinition(
        slug="specialist-market-research",
        name="市场调研智能体",
        kind="market_research",
        department_code="market_research",
        agent_type="specialist",
        output_type="market_research_report",
        description="基于任务输入形成市场研究问题、客群假设、竞品维度与验证路径。",
        guidance=(
            "你不能访问互联网，不得编造实时数据、来源、引用或已执行调研；"
            "findings[].evidence_status 只能填 task_input 或 assumption。"
            "凡是推断、未获得直接依据或需要外部核实的内容必须标为 assumption，"
            "并写明验证方法。目标客群与痛点表达为待验证假设。"
        ),
        output_model=MarketResearchResult,
    ),
    SpecialistDefinition(
        slug="specialist-content-planning",
        name="内容策划智能体",
        kind="content_planning",
        department_code="content_marketing",
        agent_type="specialist",
        output_type="content_plan",
        description="规划内容支柱、渠道假设、主题序列与可验证的指标。",
        guidance=(
            "只制定内容策划，不发布内容；渠道、触达与效果指标必须表达为假设和待验证项，"
            "不能承诺实际传播效果。不得编造客户案例、平台数据或外部来源。"
        ),
        output_model=ContentPlanResult,
    ),
    SpecialistDefinition(
        slug="specialist-copywriting",
        name="文案创作智能体",
        kind="copywriting",
        department_code="content_marketing",
        agent_type="specialist",
        output_type="copywriting_deliverable",
        description="基于已给出的受众与内容方向创作中文文案和可替换版本。",
        guidance=(
            "不得编造产品功能、价格、客户案例、认证或效果承诺；"
            "所有无法由任务输入确认的表述放入 claims_to_verify。"
            "文案只作为待审阅草稿，不代表已发布或已获得批准。"
        ),
        output_model=CopywritingResult,
    ),
    SpecialistDefinition(
        slug="specialist-image-video",
        name="图片视频创作智能体",
        kind="image_video",
        department_code="content_marketing",
        agent_type="specialist",
        output_type="media_production_pack",
        description="产出视觉概念、图片提示词、分镜和视频脚本的制作包。",
        guidance=(
            "你只能产出文本形式的视觉概念、图片提示词、分镜与视频脚本；"
            "不得声称已实际生成图片/视频，不得声称已发布、已投放或已使用付费素材。"
            "需在 limitations 中说明当前没有实际渲染媒体文件。"
        ),
        output_model=ImageVideoResult,
    ),
    SpecialistDefinition(
        slug="specialist-technology-planning",
        name="技术方案智能体",
        kind="technology_planning",
        department_code="technology_automation",
        agent_type="specialist",
        output_type="technical_plan",
        description="设计技术方案、数据与工具准备、实施步骤和风险控制。",
        guidance=(
            "你只能产出技术方案与验证准备，不得编写、运行或声称已部署/安装任何软件，"
            "不得声称已购买工具或云资源，不得编造技术能力、性能、成本或合规认证。"
            "涉及真实系统访问、敏感数据、采购、安装或部署的事项写入 "
            "data_and_tool_plan[].needs_human_approval=true 或 out_of_scope，不能执行。"
        ),
        output_model=TechnologyPlanResult,
    ),
    SpecialistDefinition(
        slug="specialist-automation-engineering",
        name="自动化工程智能体",
        kind="automation_engineering",
        department_code="technology_automation",
        agent_type="specialist",
        output_type="automation_design",
        description="设计自动化流程的触发器、步骤、审批关口、幂等与错误处理。",
        guidance=(
            "你只能设计自动化流程方案，不得声称已配置 n8n、调用外部系统、发送消息、"
            "写入业务系统或执行部署。所有对外连接、敏感数据访问和自动执行都要设置"
            "人工审批关口；不能编造凭据、接口或外部服务状态。"
            "重试必须有限，超时、失败告警、幂等与停止条件必须在设计中明确。"
        ),
        output_model=AutomationDesignResult,
    ),
    SpecialistDefinition(
        slug="tech-software-engineer",
        name="技术开发工程智能体",
        kind="technology_implementation",
        department_code="technology_automation",
        agent_type="specialist",
        output_type="technology_implementation_result",
        description="在T2隔离环境中实现批准范围内的代码与测试，并记录真实变更和测试结果。",
        guidance=(
            "仅在 T2 专用工作区、显式 AgentTool 授权和批准分支内，使用代码读取/写入、"
            "受控测试和受限 Git 工具。必须通过真实工具执行，不得编造文件、测试或结果；"
            "测试失败必须如实记录。不得 push/merge/部署、读取密钥或 .env、访问生产系统或网络，"
            "不得自我 QA 或代替人工审批。完成任务只需真实写入代码并让 tests.run 通过："
            "最近一次真实测试通过后应立即输出 final，不要执行任务未要求的 git.stage、"
            "git.commit、git.diff 或 git.status 等额外调用，以免耗尽有限的模型调用次数。"
        ),
        output_model=TechnologyImplementationResult,
    ),
    SpecialistDefinition(
        slug="tech-qa-engineer",
        name="技术质量验证智能体",
        kind="technology_qa",
        department_code="technology_automation",
        agent_type="specialist",
        output_type="technology_qa_result",
        description="独立读取实现与测试，真实运行测试并形成技术QA结论。",
        guidance=(
            "只使用只读代码、受控测试和 Git 只读工具进行独立验证；不得修改代码/提交，"
            "不得自我批准或编造测试结果。verdict=pass 只能在真实验证通过且无阻断问题时使用；"
            "发现失败/限制/阻断问题必须如实记录。不得访问生产数据、密钥/ .env 或外部网络。"
            "完成独立的 tests.run 真实运行后应立即输出 final，不要执行任务未要求的额外调用。"
        ),
        output_model=TechnologyQaResult,
    ),
    SpecialistDefinition(
        slug="specialist-quality-review",
        name="质量审核智能体",
        kind="quality_review",
        department_code="security_quality",
        agent_type="reviewer",
        output_type="quality_review",
        description="审查经理汇总、任务约束和子任务交付物是否符合验收标准。",
        guidance=(
            "只能依据提供的任务要求、验收标准、子任务产出与经理汇总审查，"
            "不得假设外部信息或编造事实。verdict 为 pass 只表示可进入人工审批，"
            "不代表已批准发布。任何阻断问题必须写进 blocking_issues，"
            "此时 verdict 不能为 pass。"
        ),
        output_model=QualityReviewResult,
    ),
)

_BY_SLUG = {definition.slug: definition for definition in SPECIALIST_DEFINITIONS}
_BY_KIND = {definition.kind: definition for definition in SPECIALIST_DEFINITIONS}
TASK_EXECUTOR_DEPARTMENT_CODES = frozenset(
    definition.department_code
    for definition in SPECIALIST_DEFINITIONS
    if definition.is_task_executor
)


def get_definition(slug: str) -> SpecialistDefinition | None:
    return _BY_SLUG.get(slug)


def get_definition_by_kind(kind: str) -> SpecialistDefinition:
    return _BY_KIND[kind]


def catalog_infos() -> list[dict[str, str]]:
    return [
        {
            "slug": definition.slug,
            "name": definition.name,
            "kind": definition.kind,
            "department_code": definition.department_code,
            "output_type": definition.output_type,
            "description": definition.description,
        }
        for definition in SPECIALIST_DEFINITIONS
    ]
