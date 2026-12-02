# tests/unit/test_dsh_preset.py — DSH 平台支持模板结构守护（TAG0018，防复发）
#
# 背景：实机验证（2026-08-21）发现 agate/assets/templates/dsh/agent.cordis.yml 的
# tool-fs-search 行缺必填配置 sampleOverCapGlobResults（DSH schemastery 校验必填，
# 无默认值），导致 preset 挂载失败、DSH 按 fail-closed 拒绝创建会话
# （agent-preset-invalid: preset "agate" failed to mount ... sampleOverCapGlobResults
# missing required value）。本文件把该缺陷固化为回归测试，防止后续编辑模板时再次缺配置。
#
# 验收对象层次：本文件只断言"模板文件结构合法 + 已知必填配置在位 + 文档章节存在"，
# 不断言真实 DSH 实例行为（那是实机验证的职责，本测试在无 DSH 的环境也要可跑）。
#
# BDD 覆盖（TAG0018 P1-requirements.md）：
#   - BDD-1  agent.cordis.yml 行列表每行非空 id/name（用例 1）
#   - BDD-2  tool-fs-search 必填配置 sampleOverCapGlobResults: false（用例 2，BDD-17 回归护栏同源）
#   - BDD-3  persona 薄身份：含模板路径引用、**不含**模板正文/会话步骤/职责边界（用例 3，2026-09-21 加严）
#   - BDD-4  preset.yml 合法且 name/description 非空（用例 4）
#   - BDD-5  SKILL.md frontmatter name: agate-protocol + description 非空（用例 5）
#   - BDD-7   SETUP.md「步骤 2-DSH」标题串（用例 6）+ 位于步骤 2 平台章节区内（用例 7）
#   - BDD-8  SETUP.md DSH 章节含 BDD-8 精确命令串（mkdir -p + 三条独立 ln -sf）（用例 6）
#   - BDD-9  DSH 章节含唯一安装脚本 install-hook.py 调用（用例 8）
#   - BDD-15 本文件 ≥5 用例（8 用例），pytest 全绿由 P4 落位后 P5 验证
#   - BDD-16 平台无关：只读仓库内文件，四条禁止项见下方"平台无关原则"
#   - BDD-17 用例 2 红/绿双态可复现（缺配置 FAIL / 在位 PASS）
#   - （2026-10-15 追加，非 TAG0018 需求）BDD-18 反向契约：模板不得含上游**已移除**的
#     DSH 包 config key——死键不报错，靠人工比对才发现，故必须显式守护
#
# 平台无关原则（BDD-16，agate 测试核心约束）：
#   1. 不写系统临时目录 —— 只读仓库内文件，无临时文件
#   2. 不假设符号链接语义 —— 不调用 islink、不创建链接；SETUP.md 里的 ln -sf 仅作文档文本断言
#   3. 不调用 DSH —— 不 spawn 任何 DSH 进程；~/.dsh 仅作为 SETUP.md 文本断言的目标路径字面量
#   4. 不依赖主目录路径 —— 仓库路径一律经 agate_root fixture 解析（conftest 上溯反推或 AGATE_ROOT 覆盖）
#
# 路径约定：
#   - 模板根 = {agate_root}/assets/templates/dsh/（agate_root fixture 指向 agate/ 子目录）
#   - SETUP.md 在 agate_root 下

import os
import re

import pytest
import yaml

# 假安装根夹具与平台接入测试共用（同目录模块；避免第二份实现漂移）
from test_platform_setup import _fake_install_root

from conftest import (
    MAPPING_ROW_RE,
    PERSONA_INTERNAL_NAME_MARKERS,
    PROTOCOL_RULE_MARKERS,
)

TEMPLATE_DIR = ("assets", "templates", "dsh")


def _js_loader():
    """容忍 agent.cordis.yml 中的 `!!js process.platform === 'win32'` 自定义标签。"""
    class Loader(yaml.SafeLoader):
        pass

    def _construct_js(loader, node):
        return node.value

    Loader.add_constructor("tag:yaml.org,2002:js", _construct_js)
    return Loader


def _read(agate_root, *parts):
    return agate_root.joinpath(*parts).read_text(encoding="utf-8")


def _load_rows(agate_root):
    """解析 agent.cordis.yml，返回行列表（每行为 dict）。"""
    text = _read(agate_root, *TEMPLATE_DIR, "agent.cordis.yml")
    data = yaml.load(text, Loader=_js_loader())
    assert isinstance(data, list), "agent.cordis.yml 顶层应为行列表"
    return data


def _frontmatter(text):
    """解析 SKILL.md 的 YAML frontmatter。"""
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    assert m, "缺少 frontmatter 块"
    return yaml.safe_load(m.group(1))


def _dsh_section(setup):
    """提取 SETUP.md「步骤 2-DSH」章节切片（标题 → 步骤 3 前）；标题缺失时 fail（红灯原因：实现缺失）。

    章节切片断言是刻意设计：install-hook.py 在 SETUP.md 其他章节（步骤 4、Windows 适配）也有
    既有引用，全局子串断言会让"DSH 章节漏写 install-hook 调用"变绿，切片断言才真正守护 BDD-9。
    """
    dsh_heading = "### 步骤 2-DSH"
    dsh_pos = setup.find(dsh_heading)
    if dsh_pos == -1:
        pytest.fail("SETUP.md 缺「### 步骤 2-DSH」标题（TAG0018 交付物未落位）")
    step3_start = setup.find("## 步骤 3")
    end = step3_start if step3_start != -1 else len(setup)
    return setup[dsh_pos:end]



# 适配层去漂移判据的来源见 `agate/tests/conftest.py`（PROTOCOL_RULE_MARKERS /
# PERSONA_INTERNAL_NAME_MARKERS / MAPPING_ROW_RE）——**单源**，多个测试文件 import，
# 避免改一处词表另一处不跟随（那正是本 PR 要消的"两套标准"形态）。


_VERIFY_SECTION_RE = re.compile(r"^## 验证清单", re.MULTILINE)


def _strip_verification_section(text):
    """去掉「验证清单」节——该节职责是"点名验证命令与预期输出"，出现文件名/变量名
    属其正常工作方式，不是复述协议规则。三个载体共用同一豁免边界。"""
    return _VERIFY_SECTION_RE.split(text, maxsplit=1)[0]

def test_dsh_agent_cordis_rows_have_id_and_name(agate_root):
    """BDD-1：每行都有 id 与 name（DSH 装配器按 id/name 解析，缺字段会挂载失败）。"""
    for row in _load_rows(agate_root):
        assert isinstance(row, dict), f"行不是 dict: {row!r}"
        assert row.get("id"), f"行缺 id: {row!r}"
        assert row.get("name"), f"行缺 name: {row!r}"


def test_dsh_tool_fs_search_has_required_config(agate_root):
    """BDD-2 + BDD-17：tool-fs-search 必须带 config.sampleOverCapGlobResults（schemastery 必填，无默认值）。

    实机复现：缺失该字段 → preset mount 失败 → DSH 拒绝创建会话（fail-closed）。
    本用例即 BDD-17 回归护栏：缺配置 FAIL / 在位 PASS 双态可复现。
    """
    rows = _load_rows(agate_root)
    fs_search = next((r for r in rows if r.get("id") == "tool-fs-search"), None)
    assert fs_search is not None, "缺少 tool-fs-search 行"
    config = fs_search.get("config") or {}
    assert config.get("sampleOverCapGlobResults") is False, (
        "tool-fs-search 缺 config.sampleOverCapGlobResults: false（DSH schemastery 必填）"
    )


def test_dsh_persona_is_thin_identity(agate_root):
    """BDD-3：persona 薄身份——指向 orchestrator-template.md 而非内嵌模板正文。

    三判据（P2-review 建议 1，核心约束 CI 护栏）：
       schema 判据：persona.config 必含 `prefix`（DSH ≥rc.8 起 persona 的必填 key；
        缺失 → preset 挂载失败 → DSH fail-closed 拒绝创建会话）。
      正判据：persona.prefix 含 {agate_root}/orchestrator-template.md 路径引用（行为规范指向模板）；
      负判据：不含模板首行标题「# Orchestrator（agate 编排 Agent）」（不复制模板全文 verbatim）。
    """
    rows = _load_rows(agate_root)
    persona = next((r for r in rows if r.get("id") == "persona"), None)
    assert persona is not None, "agent.cordis.yml 缺 persona 行"
    config = persona.get("config") or {}
    text = config.get("prefix") or ""
    assert text, "persona 行缺 config.prefix（DSH ≥rc.8 必填）"
    assert "{agate_root}/orchestrator-template.md" in text, (
        "persona 必须引用 {agate_root}/orchestrator-template.md（身份薄、协议厚）"
    )
    assert "# Orchestrator（agate 编排 Agent）" not in text, (
        "persona 不得内嵌模板正文首行标题「# Orchestrator（agate 编排 Agent）」（不复制模板全文）"
    )
    # 2026-09-21 加严：原负判据只查模板首行标题，**放任 persona 复制会话开始步骤**
    # （解析 {AGATE_WORKSPACE} / 读 active-tasks / 读 phase-cards / 职责边界四件事）。
    # 后果实证：TAG0037 改了模板的协议根回退路径，persona 副本未跟 → 把版本根
    # `~/.agate` 当协议根（实测失实）。协议内容必须单一来源（模板），适配层只做
    # 「指向 + 平台差异」——下列关键词属模板的「你是谁」「会话开始时」两节，不得复制。
    # 判据（分层，理由见模组级注释）：
    #   A. 协议规则句——三载体统一禁；
    #   B. 协议内部文件名/变量——persona 专属禁（它的职责只是"指向模板"）。
    # 锚点均经 main 版本验证：旧 persona 含 `只有你能写的文件`(1)/`会话开始时`(1)/
    # `active-tasks.md`(1)/`{AGATE_WORKSPACE}`(3) → 本判据对旧文件**会变红**（回归可证）。
    # ⚠ 不套用「验证清单」豁免：persona **没有**该节，豁免只会开旁路——复审实证
    # （在 prefix 里插一行 `## 验证清单` + 全部禁词 → 判据放行）。「当前没有该节」不等于
    # 「未来不会被加进来」；persona 用未截断原文。
    for forbidden in (*PROTOCOL_RULE_MARKERS, *PERSONA_INTERNAL_NAME_MARKERS):
        assert forbidden not in text, (
            f"persona 复述了协议内容「{forbidden}」——协议内容单一来源在 "
            f"orchestrator-template.md；persona 只做「指向 + 平台工具映射」，否则必然漂移"
        )


# ── DSH 包 required-key 契约（通用 schema 校验）─────────────────────────────
#
# 为什么需要（2026-09-16，同类故障第二次发生）：
#   本文件原有用例只断言 persona **内容**（config.text 含 orchestrator-template.md 引用），
#   不校验 **key 名是否符合 DSH 包的 schema**。DSH 40792330c0 起 persona 必填 key
#   由 `text` 改为 `prefix`，模板未跟进 → preset 挂载失败 → DSH fail-closed 拒绝建会话
#   （$.prefix missing required value；hotfix PR #325）。而原有测试**全绿**——因为
#   它查的正是那个已经失效的旧 key。
#   同类先例：tool-fs-search 的 sampleOverCapGlobResults（本文件第 3-7 行注释记录）。
#
# 维护方式：DSH 各包的 required key 来自其 src/index.ts 的 `z.object({...})` 中
#   `.required()`（或裸 `z.<type>()` 无 `.default()`）的字段。DSH 改 schema 时
#   本清单需同步——不同步则 CI 红（这正是本契约的目的：**让 schema 漂移在 CI 暴露，
#   而非等用户新开会话时才发现**）。
#
# 数据来源（harness 仓库，2026-09-16 核对）：
#   packages/preset/persona/src/index.ts          → prefix: z.string().required()
#   packages/fs/tool-fs-search/src/index.ts       → sampleOverCapGlobResults: z.boolean().required()
#   packages/todo/tool-todo/src/index.ts          → allowParallelInProgress: z.boolean().required()
#   （tool-web / tool-goal / agent-instructions 的 Config 字段全有 .default()，无 required key）
DSH_PACKAGE_REQUIRED_KEYS = {
    "@deepseek-ai/dsh-persona": ("prefix",),
    "@deepseek-ai/dsh-tool-fs-search": ("sampleOverCapGlobResults",),
    "@deepseek-ai/dsh-tool-todo": ("allowParallelInProgress",),
}

# ── DSH 包 **已移除** key 契约（反向：断言这些键**不得出现**）───────────────
#
# 与上面 required-key 契约同构，方向相反。为什么需要（2026-10-15）：
#   `backgroundMode` 在 DSH 0.2.1-alpha.1 被移除，但**模板未跟进**——留了两处
#   死键（v0.75.0 起每个版本都在）。它与上面两类故障的关键差别是**不报错**：
#   tool-subagent 的 schemastery 非 strict ⇒ 未知键被 merge 后忽略、preset 照常挂载
#   （实测 ~standard.validate 对多余键返回无 issues）⇒ 既没有挂载失败，也没有任何
#   测试变红，纯靠人工比对才被发现。
#   ⇒ 所以这条必须**显式**守护：它无法被"挂载失败"或"required-key 缺失"间接覆盖。
#
# 维护方式：某键被上游移除时，把它从模板删掉并登记到这里。语义 = 「该键已死」，
#   不是「该键有害」——重新加回来会让模板与上游 schema 漂移（未来上游若转向
#   strict 校验，即从"静默"升级为"挂载失败"）。
#
# 数据来源（harness 仓库，2026-10-15 核对）：
#   packages/subagent/tool-subagent/src/index.ts:80-99  → Config 已无 backgroundMode /
#     enableRunInBackground（移除于 3d852a1cea）；apply() 只对 persona/toolFilter 抛错。
#   上游迁移指南：docs/upgrade-guide/v0.2.1-alpha.1/subagent-activations/guide.md
#     ——「Remove `backgroundMode` and `enableRunInBackground` from `tool-subagent` rows
#     in `cordis.yml`, profile patches, and overlays.」
DSH_PACKAGE_REMOVED_KEYS = {
    "@deepseek-ai/dsh-tool-subagent": ("backgroundMode", "enableRunInBackground"),
}


def _iter_rows_deep(rows):
    """深度遍历行列表：`cordis:group` 行的 config 本身是**子行列表**（如 delegation 组），
    故受契约约束的行（tool-subagent 就在该组内）不在顶层——必须递归才能找到。

    为什么单列一个 helper：BDD-18 的 required-key 契约只用顶层 `_load_rows`（它约束的
    persona / tool-fs-search / tool-todo 恰在顶层），若这里也只用顶层，会因"找不到该包"
    而**永远红**（实测：漏递归时 `live` 为空，断言在防空跑分支上失败，而非在真正的
    死键断言上失败——红灯原因错误，等于契约失效）。
    """
    for row in rows:
        if not isinstance(row, dict):
            continue
        yield row
        nested = row.get("config")
        if isinstance(nested, list):
            yield from _iter_rows_deep(nested)


def test_dsh_package_configs_have_no_removed_keys(agate_root):
    """模板中引用 DSH 包的行，其 config **不得**含上游已移除的 key（BDD-18 的反向契约）。

    这些键不会导致挂载失败（schemastery 非 strict ⇒ 静默忽略），因此**无法**被
    "挂载失败"或 BDD-18 的 required-key 断言间接覆盖——必须显式守护，否则会静默
    重新长回来（本契约建立时，模板里确有两处这类死键）。
    """
    rows = _load_rows(agate_root)
    live = set()
    for row in _iter_rows_deep(rows):
        name = row.get("name")
        removed = DSH_PACKAGE_REMOVED_KEYS.get(name)
        if not removed:
            continue
        config = row.get("config") or {}
        assert isinstance(config, dict), (
            f"{row.get('id')} 行（{name}）的 config 须为 mapping，实际 {type(config).__name__}"
        )
        for key in removed:
            assert key not in config, (
                f"{row.get('id')} 行（{name}）含上游**已移除**的 config key `{key}`——"
                f"该键已从 DSH 包 schema 删除，留着是死键（非 strict ⇒ 静默忽略、不报错，"
                f"故无人会发现）。请从模板删除，见上游迁移指南 "
                f"docs/upgrade-guide/v0.2.1-alpha.1/subagent-activations/"
            )
        live.add(name)
    # 防"清单写了但模板没引用该包"导致空跑
    assert live, (
        f"模板中未找到任何受 removed-key 契约约束的 DSH 包行——"
        f"契约清单 {sorted(DSH_PACKAGE_REMOVED_KEYS)} 疑与模板脱节"
    )


def test_dsh_package_configs_have_all_required_keys(agate_root):
    """BDD-18：模板中每个引用 DSH 包的行，其 config 必含该包的 schema required key。

    这是**通用契约**（非单字段断言）：DSH 任意包新增/改名必填 key → 本用例红，
    避免"文件语法合法 + 内容正确，但 key 不符 schema → 挂载失败且测试全绿"的故障模式。
    """
    rows = _load_rows(agate_root)
    checked = []
    for row in rows:
        name = row.get("name")
        if name not in DSH_PACKAGE_REQUIRED_KEYS:
            continue
        config = row.get("config")
        if config is None:
            config = {}
        assert isinstance(config, dict), (
            f"{row.get('id')} 行（{name}）的 config 须为 mapping，实际 {type(config).__name__}"
        )
        for key in DSH_PACKAGE_REQUIRED_KEYS[name]:
            assert key in config, (
                f"{row.get('id')} 行（{name}）缺 schema 必填 config key `{key}`——"
                f"该包 src/index.ts 中 `{key}` 为 required，缺失 → preset 挂载失败 → "
                f"DSH fail-closed 拒绝创建会话"
            )
        checked.append(name)
    # 防"清单写了但模板没引用该包"导致空跑
    assert checked, (
        "模板中未找到任何带 required-key 契约的 DSH 包行——"
        f"契约清单 {sorted(DSH_PACKAGE_REQUIRED_KEYS)} 疑与模板脱节"
    )


def test_dsh_preset_yml_has_name_and_description(agate_root):
    """BDD-4：preset.yml 需含 GUI 选择器展示用的 name/description（产品级要求，非 schema 强制）。"""
    data = yaml.safe_load(_read(agate_root, *TEMPLATE_DIR, "preset.yml"))
    assert data.get("name"), "preset.yml 缺 name"
    assert data.get("description"), "preset.yml 缺 description"


def test_dsh_skill_frontmatter_valid(agate_root):
    """BDD-5：SKILL.md frontmatter 需含 name: agate-protocol 与 description（DSH 技能目录按名发现）。"""
    fm = _frontmatter(_read(agate_root, *TEMPLATE_DIR, "SKILL.md"))
    assert fm.get("name") == "agate-protocol", "SKILL.md frontmatter name 应为 agate-protocol"
    assert fm.get("description"), "SKILL.md frontmatter 缺 description"


def test_dsh_setup_section_documents_declarative_form(agate_root):
    """BDD-7（标题串）+ BDD-8：SETUP.md 的 DSH 章节须写**现行**接入形态（声明式 profile patch）。

    **本用例 2026-09-24 改写**：原先断言三条 `ln -sf` 到 `~/.dsh/.agent-presets/agate/`——
    那套机制 DSH ≥0.1.7-alpha.1 起**已不被读取**（上游 skill 原文 "Nothing reads that
    directory any more."）。旧断言把**死形态**固化成"正确"，正是它让"文档与工具长期报 ✅
    而 DSH 里根本没有该模式"（实测 2026-09-20 之后零 agate 会话）无人发现。
    守护对象改为"DSH 真正读取的位置"。
    """
    setup = _read(agate_root, "SETUP.md")
    assert "步骤 2-DSH" in setup, "SETUP.md 缺「步骤 2-DSH」章节"
    section = _dsh_section(setup)
    assert "agate-setup.py" in section, "DSH 章节缺 agate-setup.py 接入命令"
    assert "cordis.patch.yml" in section, "DSH 章节须说明落点是 profile 的 cordis.patch.yml"
    assert "~/.dsh/profiles/" in section, "DSH 章节缺 profile 目录路径"
    assert "@deepseek-ai/dsh-agent-preset" in section, "DSH 章节缺声明插件名"
    assert "preset-agate" in section, "DSH 章节缺 loader 行 id（preset-agate）"
    assert "plugins:" in section, "DSH 章节缺手工兜底的 plugins 片段"
    assert ".agent-presets/agate/agent.cordis.yml" not in section, (
        "DSH 章节仍在教旧死形态（.agent-presets）——DSH 已不读取该目录"
    )


def test_dsh_setup_dsh_section_within_step_2(agate_root):
    """BDD-7 位置判据：DSH 章节标题必须位于步骤 2 平台章节区内（## 步骤 2 与 ## 步骤 3 之间）。

    对应 P2-design 决策 D-1：DSH 小节为步骤 2 区内最后一个 h3（Windows 小节后、步骤 3 前），
    与 Claude Code/OpenCode/Windows 小节同构——用户按既有路径可找到。
    """
    setup = _read(agate_root, "SETUP.md")
    step2_start = setup.find("## 步骤 2：")
    step3_start = setup.find("## 步骤 3")
    dsh_pos = setup.find("### 步骤 2-DSH")
    assert step2_start != -1, "SETUP.md 缺「步骤 2」章节"
    assert step3_start != -1, "SETUP.md 缺「步骤 3」章节"
    assert dsh_pos != -1, "SETUP.md 缺「### 步骤 2-DSH」标题"
    assert step2_start < dsh_pos < step3_start, (
        "「步骤 2-DSH」必须位于步骤 2 平台章节区内（## 步骤 2 之后、## 步骤 3 之前）"
    )


def test_dsh_setup_section_has_install_hook_call(agate_root):
    """BDD-9：不发明新结构——DSH 章节须含唯一安装脚本 install-hook.py 调用。

    章节切片断言（见 _dsh_section docstring）：SETUP.md 步骤 4 / Windows 适配已有既有
    install-hook.py 引用，全局断言无法守护"DSH 章节漏写调用"；全仓无 per-platform installer
    的核查（BDD-9 后半）由 P4 grep 复证 + P6 完成标准 #5 兜底，不进本单测。
    """
    setup = _read(agate_root, "SETUP.md")
    section = _dsh_section(setup)
    # 只断言脚本路径，不硬编码解释器名（python3/python，R2 平台无关约束——解释器名在
    # Windows 上可能是 python，见 AGENTS.md 测试约定「不允许裸 python3」）
    assert "~/.agate/scripts/install-hook.py" in section, (
        "SETUP.md DSH 章节缺 install-hook.py 调用（唯一安装脚本；不引入 per-platform installer）"
    )


def test_dsh_skill_avoids_protocol_content_and_duplicate_mapping(agate_root):
    """DSH SKILL.md：不复述协议规则，且**不再重复工具映射**（单一来源 = persona）。

    2026-09-21 复审修正两处：
      (1) 原判据锚点含 `AGATE_WORKSPACE`/`phase-cards`，而旧文件里这两词**都落在被豁免的
          「验证清单」节内** → 判据对旧文件不变红（**死判据**，不是回归测试）。现改用
          `PROTOCOL_RULE_MARKERS`（协议规则句）+ **映射单一来源**判据。
      (2) 原判据漏了 `active-tasks.md`——它恰是旧文件里**唯一落在豁免区外**的旁路词。

    回归可证：main 版 SKILL.md 含「| 更新状态 | … active-tasks.md |」映射行 → 映射判据变红。
    """
    skill = agate_root.joinpath("assets", "templates", "dsh", "SKILL.md")
    text = skill.read_text(encoding="utf-8")
    body = _strip_verification_section(text)  # 豁免「验证清单」节（理由见下）

    for forbidden in PROTOCOL_RULE_MARKERS:
        assert forbidden not in body, (
            f"DSH SKILL.md 复述了协议规则「{forbidden}」——单一来源在模板"
        )
    # 映射单一来源：DSH 有 persona 层，映射已在那里；SKILL.md 不得再有映射表。
    # 判据用映射表的**行特征**（职责→工具 的表格行），不用文件名——因为文件名在
    # 「验证清单」节里是合法的（该节职责即点名验证命令与预期输出）。
    # 用正则（`MAPPING_ROW_RE`，单源在 conftest）而非字面量——复审实测字面量会被
    # `|读状态|`（管道无空格）绕过。格式变体（bullet 形式、职责标签改名）仍无法穷尽，
    # 属关键词判据上限，见 conftest 的已知限制登记。
    hit = MAPPING_ROW_RE.search(body)
    assert hit is None, (
        f"DSH SKILL.md 仍含工具映射表行「{hit.group(0).strip() if hit else ''}」——"
        f"映射单一来源应为 agent.cordis.yml 的 persona（否则两处维护必然漂移）"
    )


def test_dsh_skill_mapping_pointer_targets_exist(agate_root):
    """SKILL.md 指向 `agent.cordis.yml` 取工具映射——该指针的**两个目标都必须存在**。

    2026-09-21 复审发现：工具映射收敛到 persona 后，SKILL.md 的无-preset 入口指向
    `agent.cordis.yml`，但既未给基路径、也无测试守护其目标存在（悬空指针风险）。
    本用例锁定：① 正文确实声明了该指针；② 模板源路径存在且**含映射**（否则收敛是空的）。
    """
    skill = agate_root.joinpath("assets", "templates", "dsh", "SKILL.md")
    text = skill.read_text(encoding="utf-8")
    assert "persona.config.prefix" in text, "SKILL.md 应指明从 persona.config.prefix 取映射"
    # 2026-09-24：指针只指向**模板源**——旧的"安装后位置 ~/.dsh/.agent-presets/..." 在
    # DSH ≥0.1.7-alpha.1 下已不被读取、`agate-setup.py` 也不再创建，属悬空指针。
    assert "{agate_root}/assets/templates/dsh/agent.cordis.yml" in text, (
        "SKILL.md 须给出模板源路径（安装后位置已不存在）"
    )
    assert ".agent-presets/agate/agent.cordis.yml" not in text, (
        "SKILL.md 不得再把 .agent-presets 当安装后位置（该目录已不被 DSH 读取）"
    )
    agent = agate_root.joinpath("assets", "templates", "dsh", "agent.cordis.yml")
    assert agent.is_file(), "指针目标（模板源 agent.cordis.yml）必须存在"
    # 目标里必须真有映射——否则"单一来源"指向的是空处
    rows = _load_rows(agate_root)
    persona = next((r for r in rows if r.get("id") == "persona"), None)
    prefix = (persona or {}).get("config", {}).get("prefix", "")
    for tool in ("subagent", "read", "bash"):
        assert tool in prefix, f"persona 映射应含工具「{tool}」（SKILL.md 的指针指向它）"


# ── 声明式 preset 生成与接入/卸载（2026-09-24）────────────────────────────────
#
# 背景：DSH ≥0.1.7-alpha.1（d1e22a7e24）起**不再读取** `~/.dsh/.agent-presets/<id>/`。
# 上述守护（旧 BDD-8 断言三条 ln -sf）把死形态固化为"正确"，于是工具长期报 ✅ 而
# DSH 里该模式已消失。本节守护**现行**形态：从两个权威模板生成声明块 → 写入 profile 的
# `cordis.patch.yml` → 可精确摘除。


def _dsh_common(agate_root):
    """导入被测的 agate_common（scripts 目录在 agate_root 下）。"""
    import sys as _sys
    p = str(agate_root / "scripts")
    if p not in _sys.path:
        _sys.path.insert(0, p)
    import agate_common
    return agate_common


def test_dsh_preset_block_preserves_persona_byte_for_byte(agate_root):
    """**回归**：生成的声明块必须**逐字**保留模板内容。

    为什么单测这条：转换（模板行列表 → 声明 `plugins:`）极易静默丢内容。本任务第一版
    用"行首是 `#` 就丢"过滤注释，结果把 persona `>-` 块标量里的 markdown 标题
    （`## 第一步（必须）` / `## DSH 工具映射` / `## 平台注意（DSH 特有）`）**删掉 3 个**——
    而 YAML 仍能解析、实机仍能挂载，**没有任何报错**。故此处按解析后的字段逐字比对。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))
    assert block, "应能生成声明块"

    class _L(yaml.SafeLoader):
        pass

    _L.add_multi_constructor("tag:yaml.org,2002:", lambda loader, tag, node: None)
    _L.add_multi_constructor("!", lambda loader, tag, node: None)
    orig = yaml.load(_read(agate_root, "assets/templates/dsh/agent.cordis.yml"), Loader=_L)
    new = yaml.load(block, Loader=_L)
    new_rows = new[0]["insert"][0]["config"]["plugins"]

    assert len(new_rows) == len(orig), f"插件行数须一致: {len(orig)} → {len(new_rows)}"
    o_prefix = orig[0]["config"]["prefix"]
    n_prefix = new_rows[0]["config"]["prefix"]
    assert n_prefix == o_prefix, "persona prefix 必须逐字一致（不得丢任何行）"
    for heading in ("第一步（必须）", "DSH 工具映射", "平台注意（DSH 特有）"):
        assert heading in n_prefix, f"persona 内的小节标题被吞掉: {heading}"


def test_dsh_preset_block_declares_metadata_and_renamed_plugin(agate_root):
    """声明须含 id/name/description/order，且旧包名已替换为 0.1.7 的现存包。"""
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    class _L(yaml.SafeLoader):
        pass

    _L.add_multi_constructor("tag:yaml.org,2002:", lambda loader, tag, node: None)
    _L.add_multi_constructor("!", lambda loader, tag, node: None)
    row = yaml.load(block, Loader=_L)[0]["insert"][0]
    cfg = row["config"]
    assert row["id"] == "preset-agate" and cfg["id"] == "agate"
    for k in ("name", "description", "order", "plugins"):
        assert cfg.get(k), f"声明缺字段 {k}"
    # 模板里的旧包名在 0.1.7 已不存在；不替换会导致**激活失败**（DSH skill 明确警告包改名）
    assert "dsh-workflow-worker-thread" not in block, "旧包名未替换（0.1.7 会导致激活失败）"
    assert "@deepseek-ai/dsh-workflow-ptc" in block, "应替换为现存包 dsh-workflow-ptc"


def test_dsh_block_apply_and_strip_are_symmetric_and_idempotent(agate_root):
    """托管块：幂等写入（重复跑不叠加）+ 精确摘除（只动两行之间，用户内容不受影响）。"""
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))
    user = "# 用户自己的 patch\n- id: sandbox-policy\n  name: '@deepseek-ai/dsh-sandbox-policy'\n"

    once = ac.dsh_apply_block(user, block)
    twice = ac.dsh_apply_block(once, block)
    assert once.count(ac.DSH_BLOCK_BEGIN) == 1
    assert twice.count(ac.DSH_BLOCK_BEGIN) == 1, "重复写入不得叠加"
    assert twice == once, "幂等：第二次写入应与第一次结果相同"

    stripped, had = ac.dsh_strip_block(twice)
    assert had and ac.DSH_BLOCK_BEGIN not in stripped
    # 用户内容逐字保留
    assert "- id: sandbox-policy" in stripped
    assert "# 用户自己的 patch" in stripped

    _text2, had2 = ac.dsh_strip_block(stripped)
    assert not had2, "无块时不应报告已移除"


def test_dsh_register_and_uninstall_roundtrip(run_cli, python_exe, agate_scripts,
                                              agate_root, tmp_path):
    """端到端：`agate-setup.py` 写入声明块 → `--list` 认它 → `--uninstall` 精确摘除。

    用假 DSH_HOME（`profiles/web/cordis.patch.yml`），不碰真实 `~/.dsh`。
    """
    dsh_home = tmp_path / "dshhome"
    patch = dsh_home / "profiles" / "web" / "cordis.patch.yml"
    patch.parent.mkdir(parents=True)
    patch.write_text("- id: sandbox-policy\n  config:\n    mode: workspace-write\n",
                     encoding="utf-8")
    _home, iroot = _fake_install_root(tmp_path, agate_root)

    env = {"HOME": str(tmp_path / "home"), "USERPROFILE": str(tmp_path / "home"),
           "AGATE_HOME": str(iroot), "AGATE_ROOT": "", "DSH_HOME": str(dsh_home)}
    (tmp_path / "home").mkdir(exist_ok=True)

    res = run_cli(python_exe, str(agate_scripts / "agate-setup.py"),
                  "--scope", "global", "--platform", "dsh", env=env)
    assert res.returncode == 0, res.output
    text = patch.read_text(encoding="utf-8")
    assert "preset-agate" in text and "@deepseek-ai/dsh-agent-preset" in text, res.output
    assert "- id: sandbox-policy" in text, "用户内容必须保留"

    listed = run_cli(python_exe, str(agate_scripts / "agate-setup.py"), "--list", env=env)
    assert "preset-agate" in listed.output, f"--list 应报告声明块:\n{listed.output}"
    assert "❌" not in listed.output, f"--list 不应报缺失:\n{listed.output}"

    un = run_cli(python_exe, str(agate_scripts / "agate-setup.py"),
                 "--uninstall", "--scope", "global", env=env)
    assert un.returncode == 0, un.output
    after = patch.read_text(encoding="utf-8")
    assert "preset-agate" not in after, f"卸载应摘除声明块:\n{after}"
    assert "- id: sandbox-policy" in after, "卸载不得动用户其它内容"


def test_uninstall_removes_legacy_dead_preset_dir(run_cli, python_exe, agate_scripts,
                                                  agate_root, tmp_path):
    """卸载须清掉旧死目录（DSH 已不读它，留着会继续误导"已接入"）。"""
    dsh_home = tmp_path / "dshhome"
    (dsh_home / "profiles" / "web").mkdir(parents=True)
    (dsh_home / "profiles" / "web" / "cordis.patch.yml").write_text("[]\n", encoding="utf-8")
    legacy = dsh_home / ".agent-presets" / "agate"
    legacy.mkdir(parents=True)
    _home, iroot = _fake_install_root(tmp_path, agate_root)
    # 指向本安装的软链（归属可证）→ 应被删
    (legacy / "preset.yml").symlink_to(iroot / "v9.9.9" / "agate"
                                       / "assets" / "templates" / "dsh" / "preset.yml")
    # 用户自己的实体文件 → 必须保留
    (legacy / "user-note.txt").write_text("mine\n", encoding="utf-8")

    (tmp_path / "home").mkdir(exist_ok=True)
    env = {"HOME": str(tmp_path / "home"), "USERPROFILE": str(tmp_path / "home"),
           "AGATE_HOME": str(iroot), "AGATE_ROOT": "", "DSH_HOME": str(dsh_home)}
    res = run_cli(python_exe, str(agate_scripts / "agate-setup.py"),
                  "--uninstall", "--scope", "global", env=env)
    assert res.returncode == 0, res.output
    assert not os.path.lexists(legacy / "preset.yml"), "指向本安装的旧死目录产物应被清"
    assert (legacy / "user-note.txt").is_file(), "用户文件不得被删"


# ── DSH 托管块：容忍 DSH 自己的追加条目 + 重写时保留它们 ─────────────────────
#
# 实测背景（2026-11-10）：DSH 会把 profile patch **解析后重新序列化** ⇒ ① `>-` 折叠标量
# 重新折行；② 它自己的 `- id: agent-preset-registry`（列 0 顶层条目）被写进我们的定界符
# **之内**。原实现有两处问题：
#   · `_dsh_block_matches_installed` 用**逐字文本相等** ⇒ 该情形**永远报"不一致"**（误报）；
#   · `dsh_apply_block` **先删光两定界符之间再追加** ⇒ 照 `--list` 的"重跑接入刷新"去做，
#     会**删掉 DSH 的注册条目**（真损坏，不是误报）。
#
# 判据改为**语义**：我们生成的顶层条目是否都还在（外来条目忽略、空白折叠忽略）。

_FOREIGN = (
    "- id: agent-preset-registry\n"
    "  name: \"@deepseek-ai/dsh-agent-preset-registry\"\n"
    "  config:\n"
    "    default: standard\n"
    "    selectedDefault: standard\n"
)


def test_dsh_apply_block_preserves_foreign_entry_inside_block(agate_root):
    """重写托管块时，**块内**的外来顶层条目必须保留（否则重跑会删掉 DSH 注册项）。"""
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    # 模拟 DSH 已把注册条目写进块内（定界符之内、END 之前）
    installed = block.replace(
        ac.DSH_BLOCK_END, _FOREIGN + "\n" + ac.DSH_BLOCK_END)
    text = "# user patch\n" + installed + "\n"

    new = ac.dsh_apply_block(text, block)
    assert "agent-preset-registry" in new, (
        "重写托管块不得删除块内外来条目（照 --list 的引导重跑会损坏 DSH 接入）")
    assert new.count(ac.DSH_BLOCK_BEGIN) == 1
    # 外来条目仍在块内（BEGIN 与 END 之间）
    body = new.split(ac.DSH_BLOCK_BEGIN, 1)[1].split(ac.DSH_BLOCK_END, 1)[0]
    assert "agent-preset-registry" in body


def test_dsh_block_matches_ignores_foreign_and_folding(agate_root):
    """DSH 追加条目 + 折叠标量重折行 ⇒ 仍判「一致」（原逐字比对恒报不一致）。"""
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    installed = block.replace(
        ac.DSH_BLOCK_END, _FOREIGN + "\n" + ac.DSH_BLOCK_END)
    assert ac.dsh_block_matches(installed, block) is True, (
        "DSH 追加条目/重折行属正常，不应报「已过期或被手改」")

    # 折行：**只在 `>-` 折叠标量内部**把相邻同缩进内容行合并（这才是 DSH 重序列化的效果）。
    # ⚠️ 不能用 `re.sub(r"(\n\s+)(?=\S)", " ")` 这类写法——它把**缩进本身**也吞掉，
    # 构造的是"YAML 已非法"的输入，断言 True 证明不了折叠等价（评审指出的假绿）。
    def _fold_scalar(text):
        lines, out, ind, inside, content_ind = text.splitlines(), [], 0, False, None
        for ln in lines:
            if not inside:
                out.append(ln)
                if re.search(r":\s*>-\s*$", ln):
                    inside, ind, content_ind = True, len(ln) - len(ln.lstrip()), None
                continue
            stripped = ln.lstrip()
            cur = len(ln) - len(stripped)
            if stripped and cur <= ind:      # 标量结束
                inside = False
                out.append(ln)
                continue
            if not stripped:
                out.append("")
                continue
            if content_ind is None:
                content_ind = cur
            # 同缩进的内容行 ⇒ YAML 折叠成一行（更深的续行保留换行）
            if cur == content_ind and out and out[-1].strip() and not re.search(r":\s*>-\s*$", out[-1]):
                out[-1] = out[-1] + " " + stripped
            else:
                out.append(ln)
        return "\n".join(out) + "\n"

    folded = _fold_scalar(block)
    assert folded != block, "前提：折行须确实改变了文本（否则本断言无鉴别力）"
    assert ac.dsh_block_matches(folded, block) is True, (
        "折叠标量重折行属语义等价，不应报不一致")

    # 反向：**缩进被破坏**（YAML 语义已变）不得被判一致
    broken_indent = block.replace("\n          - id: tool-web", "\n- id: tool-web", 1)
    assert ac.dsh_block_matches(broken_indent, block) is False, (
        "缩进被破坏会改变 YAML 结构，必须判不一致（防判据连缩进都不敏感）")


def test_dsh_block_matches_detects_real_content_change(agate_root):
    """真内容变化（我们的插件条目被删/改）仍必须判「不一致」。"""
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    removed = block.replace("- id: tool-web\n", "- id: tool-web-REMOVED\n")
    assert ac.dsh_block_matches(removed, block) is False, "条目被改必须能检出"

    deleted = re.sub(r"- id: tool-web\n(?:[ \t].*\n)*", "", block)
    assert ac.dsh_block_matches(deleted, block) is False, "条目被删必须能检出"


def test_dsh_list_warning_states_rewrite_consequence(run_cli, python_exe, agate_scripts,
                                                     agate_root, tmp_path):
    """`--list` 的告警须**如实说明重跑会重写块内内容**，不得引导无脑重跑。

    原实现断言源码不含某短语——那证明不了新文案存在/正确（文案写错仍绿，评审指出的假绿）。
    这里改为**实跑 `--list`**，断言真实输出同时满足：
      ① 不再出现破坏性引导「重跑接入刷新」；
      ② 明确写出「重写块内内容」这一后果。
    """
    dsh_home = tmp_path / "dshhome"
    patch = dsh_home / "profiles" / "web" / "cordis.patch.yml"
    patch.parent.mkdir(parents=True)
    _home, iroot = _fake_install_root(tmp_path, agate_root)

    # 写入一个**真内容被改**的块（删掉一个插件条目）⇒ 必然触发告警
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))
    damaged = re.sub(r"(?m)^[ \t]*- id: tool-web\n(?:[ \t].*\n)*", "", block)
    assert damaged != block, "前提：须确实改坏块"
    patch.write_text("# user\n" + damaged + "\n", encoding="utf-8")

    env = {"HOME": str(tmp_path / "home"), "USERPROFILE": str(tmp_path / "home"),
           "AGATE_HOME": str(iroot), "AGATE_ROOT": "", "DSH_HOME": str(dsh_home)}
    (tmp_path / "home").mkdir(exist_ok=True)

    listed = run_cli(python_exe, str(agate_scripts / "agate-setup.py"), "--list", env=env)
    out = listed.output
    assert "⚠️" in out and "不一致" in out, f"块被改坏应告警:\n{out}"
    assert "重跑接入刷新" not in out, (
        f"不得再给「重跑接入刷新」这种会改动块内容的无脑建议:\n{out}")
    assert "重写块内内容" in out, (
        f"告警须如实说明重跑会重写块内内容（否则用户不知后果）:\n{out}")


def test_dsh_apply_block_replaces_our_stale_insert_not_duplicates(agate_root):
    """**版本升级**：旧块里我们自己的 `- insert:` 必须被**替换**，不得作为"外来条目"保留。

    原实现按「归一化后是否等于本次生成」判外来 ⇒ 升级时旧 `- insert:` 文本必然不同
    （插件增删/改名），被误判为外来而保留 ⇒ 块内出现**两个** `- insert:`
    ⇒ preset 重复注册（实测 v0.83.0 的块重写后 insert count = 2）。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    # 模拟旧版本生成的块：插件列表不同（升级后增删了插件）
    stale = re.sub(r"(?m)^[ \t]*- id: tool-web\n(?:[ \t].*\n)*", "", block)
    assert stale != block, "前提：stale 块须与当前生成块不同"
    text = "# user patch\n" + stale + "\n"

    new = ac.dsh_apply_block(text, block)
    body = new.split(ac.DSH_BLOCK_BEGIN, 1)[1].split(ac.DSH_BLOCK_END, 1)[0]
    assert body.count("- insert:") == 1, (
        f"块内应只有 1 个 insert，实得 {body.count('- insert:')}（旧条目被当外来条目保留了）")
    assert new.count(f"id: preset-{ac.DSH_PRESET_ID}") == 1, "preset 不得重复注册"
    # 旧内容确实被新内容替换
    assert "tool-web" in body, "应替换为当前生成的内容"
    assert ac.dsh_block_matches(ac.dsh_extract_block(new), block) is True


def test_dsh_apply_block_keeps_foreign_while_replacing_stale_ours(agate_root):
    """升级 + 块内有 DSH 外来条目：**同时**满足"替换我们的"与"保留它的"。"""
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    stale = re.sub(r"(?m)^[ \t]*- id: tool-web\n(?:[ \t].*\n)*", "", block)
    with_foreign = stale.replace(
        ac.DSH_BLOCK_END, _FOREIGN + "\n" + ac.DSH_BLOCK_END)

    new = ac.dsh_apply_block("# user\n" + with_foreign + "\n", block)
    body = new.split(ac.DSH_BLOCK_BEGIN, 1)[1].split(ac.DSH_BLOCK_END, 1)[0]
    assert body.count("- insert:") == 1, "我们的旧条目须被替换，不得重复"
    assert "agent-preset-registry" in body, "DSH 外来条目须保留"
    assert body.count("- id: agent-preset-registry") == 1, "外来条目不得重复"
    # 幂等：再跑一次，**块体**不得再变（块外空行有既有摆动，不在本用例断言面内）
    again = ac.dsh_apply_block(new, block)
    body2 = again.split(ac.DSH_BLOCK_BEGIN, 1)[1].split(ac.DSH_BLOCK_END, 1)[0]
    assert body2 == body, "块体重写须幂等（否则反复重跑会累积内容）"


def test_dsh_apply_block_replaces_entry_even_if_user_edited_anchor_id(agate_root):
    """块内**手改** `preset-agate` id ⇒ 该条目仍算我们的（仍须替换，不得重复）。

    只按 `id: preset-agate` 判归属时，用户手改 id 会让该条目被误判为外来而保留
    ⇒ 块内出现两个 `- insert:`（实测 insert count = 2）。定界符文案已明写
    "手改会在下次接入时被覆盖" ⇒ 替换是**预期行为**。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    hand = block.replace(f"id: preset-{ac.DSH_PRESET_ID}", "id: preset-MYEDIT")
    assert hand != block, "前提：须确实改掉了锚点 id"

    new = ac.dsh_apply_block("# user\n" + hand + "\n", block)
    body = new.split(ac.DSH_BLOCK_BEGIN, 1)[1].split(ac.DSH_BLOCK_END, 1)[0]
    assert body.count("- insert:") == 1, (
        f"手改 id 的旧条目仍须被替换，实得 insert={body.count('- insert:')}")
    assert "preset-MYEDIT" not in body, "旧的手改内容应被覆盖（定界符已声明此行为）"
    assert ac.dsh_block_matches(ac.dsh_extract_block(new), block) is True


def test_dsh_is_ours_does_not_confuse_dsh_registry_prefix(agate_root):
    """DSH 注册项包名是我们包名的**前缀**（`...-preset` vs `...-preset-registry`）⇒ 不得误判。

    若拿包名当锚点，`@deepseek-ai/dsh-agent-preset` 是 `@deepseek-ai/dsh-agent-preset-registry`
    的前缀 ⇒ DSH 的外来条目会被判成"我们的"而被**删掉**（正是本次要修的真损坏）。
    """
    ac = _dsh_common(agate_root)
    assert ac._dsh_is_ours(_FOREIGN) is False, (
        "DSH 注册项是外来条目，不得判为我们的（否则重写会删掉它）")
    ours = ac._dsh_top_level_items(ac._dsh_block_body(ac.dsh_preset_block(str(agate_root))))
    assert ours and all(ac._dsh_is_ours(i) for i in ours), "我们生成的条目须都判为我们的"


def test_dsh_block_matches_detects_duplicate_insert(agate_root):
    """块内出现**两个** `- insert:` ⇒ 必须判不一致（防"重复注册"假阴性）。

    纯 set 超集判断下，两个 insert 仍满足"我们生成的条目都在"⇒ 判 ✅。而 insert=2 正是
    旧版 `dsh_apply_block` 的破坏性产物（实测 v0.83.0 的块重写后 insert count = 2）。
    若不查重复，这些用户会一直看到 ✅、永远不被告知"重跑即可修好"。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))
    body = ac._dsh_block_body(block)

    # 把块体原样**再放一遍** ⇒ 两个 insert（模拟旧实现的重复写入结果）
    dup = (ac.DSH_BLOCK_BEGIN + "\n" + body.strip("\n") + "\n"
           + body.strip("\n") + "\n" + ac.DSH_BLOCK_END + "\n")
    assert ac._dsh_block_body(dup).count("- insert:") == 2, "前提：须构造出 2 个 insert"
    assert ac.dsh_block_matches(dup, block) is False, (
        "重复的 insert 属真实损坏（preset 重复注册），不得判一致")

    # 反向护栏：正常的 1 个 insert 仍须判一致（防把判据改成一刀切 False）
    assert ac.dsh_block_matches(block, block) is True


# ── DSH 0.2.x 语义对齐（2026-11-27，v0.2.3-alpha.2 实机复验）──────────────────
#
# 三处都是**描述性陈述失准**（不是机制失效），但错得有害：编排者照它做会走错路。
# 判据一律落在生成产物上（模板 → 块），不靠读模板文本猜。


def _JsLoader():
    """带 `!!js` 构造器的 SafeLoader（DSH 的 YAML 方言；测试里把它当标量读）。"""
    class _L(yaml.SafeLoader):
        pass
    _L.add_constructor("tag:yaml.org,2002:js", lambda loader, node: loader.construct_scalar(node))
    return _L


def test_preset_delegation_declares_interrupt_explicitly(agate_root):
    """`tool-subagent-control` 须**显式**声明 `interrupt`，不依赖插件默认值。

    DSH 0.2.2-rc.1 起，base bundle 与官方 standard/cordis/ptc preset 都设
    `config.interrupt: false`（模型不再获得 `interrupt_agent`）。Agateon 需要该能力
    （dispatch-protocol「subagent 超时判定」要求能停掉卡死的 subagent）⇒ 必须显式写
    `true`：插件当前默认也是 true，但那属上游实现细节，改默认值就会静默改变本协议行为。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))
    assert block, "预设块生成失败"

    # 块是 `- insert:` 列表，可直接解析（!!js 用占位构造器）
    docs = yaml.load(block, Loader=_JsLoader())
    preset = docs[0]["insert"][0]
    plugins = preset["config"]["plugins"]

    delegation = next(p for p in plugins if p["id"] == "delegation")
    control = next(c for c in delegation["config"] if c["id"] == "tool-subagent-control")
    assert control.get("config", {}).get("interrupt") is True, (
        "tool-subagent-control 须显式 config.interrupt: true"
        f"（实际 {control.get('config')!r}）；否则一旦上游把默认值改成 false，"
        "Agateon 会在无任何报错的情况下失去 interrupt_agent"
    )


def test_preset_persona_does_not_claim_delegation_is_background(agate_root):
    """persona 不得再称 `subagent`「默认后台」——0.2.1-alpha.1 起是 activation-only。

    该说法有害：编排者会去 `job_output` 等一个永远不会出现的 job（委派结果由运行时
    通知送达）。本条锁住措辞与机制说明，防回退。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    assert "默认后台" not in block, (
        "不得再写「默认后台」：DSH 0.2.1-alpha.1 起委派为 activation-only，"
        "没有前台/后台之分"
    )
    assert "activation-only" in block, (
        "须写明委派是 activation-only（这是编排者最容易踩的机制变更）"
    )
    assert "job_output" in block, "须说明「subagent 结果不走 job」这一关键区别"


def test_preset_persona_maps_need_confirm_to_ask_user(agate_root):
    """协议里的 `[NEED_CONFIRM]` 须有 DSH 工具落点（`ask_user_question`）。

    persona 此前只列了派发/读文件/跑 gate 等，**没有**「向人提问」的映射 ⇒ agent 会退化成
    散文提问后干等（DSH 下用户不回答就是卡住）。协议要求拿不准方向时停下找人，这条必须有落点。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))

    # ⚠️ 必须**限定在 persona 的工具映射节内**断言。`ask_user_question` 在 plan-mode
    # 段落里也出现（那是 DSH 自带的说明文本），全块 grep 会被它满足 ⇒ 假绿
    # （实测：删掉 persona 那行后测试仍通过）。
    persona = next(
        p for p in yaml.load(block, Loader=_JsLoader())
        [0]["insert"][0]["config"]["plugins"] if p["id"] == "persona"
    )
    prefix = persona["config"]["prefix"]
    mapping = prefix.split("## 平台注意")[0]
    assert "ask_user_question" in mapping, (
        "persona 的**工具映射节**须把 [NEED_CONFIRM] 映射到 ask_user_question；"
        f"实际映射节为：{mapping[-400:]!r}"
    )
    assert "NEED_CONFIRM" in mapping, (
        "须点明这是协议 [NEED_CONFIRM] 的落点（而不只是列一个工具名）"
    )


def test_preset_does_not_author_removed_list_agents_subpath(agate_root):
    """生成块**不得**授权 `.../list-agents` 子路径——它已从包 exports 移除，会让 preset 挂载失败。

    Given 生成好的 preset 块
    When 检查其中的插件行
    Then 无任何行把 `name` 指到 `@deepseek-ai/dsh-tool-subagent-control/list-agents`。

    为什么（本批真故障）：该子路径自 DSH **0.2.2-rc.5** 起从 `exports` 移除（上游指南
    `v0.2.1-rc.1/subagent-control-tools` 明文要求删该行；`list_agents` 改由
    `tool-subagent-control` 根入口注册）。实测 `require(...list-agents)` →
    `ERR_PACKAGE_PATH_NOT_EXPORTED` ⇒ **preset 挂载失败**，表现为「选 Agateon 编排者建会话
    失败」，且失败不进启动日志（被降级为 registry 的 broken 状态），很难查。
    这条用例只认**配置行**（`id:`/`name:` 开头），不误伤解释性注释。
    """
    ac = _dsh_common(agate_root)
    block = ac.dsh_preset_block(str(agate_root))
    assert block, "预设块生成失败"

    offenders = [
        line for line in block.splitlines()
        if re.match(r"^\s+-\s+(id|name):", line) and "list-agents" in line
    ]
    assert not offenders, (
        "生成块仍在授权已移除的 `/list-agents` 子路径（会让 preset 挂载失败）："
        f"{offenders}"
    )
    # 反向护栏：`tool-subagent-control` 的**根入口**仍须在（名单由它一并注册，
    # 若把它也删了，list_agents 就真没了）。
    assert re.search(r"name:\s+'@deepseek-ai/dsh-tool-subagent-control'\s*$", block, re.MULTILINE), (
        "根入口 tool-subagent-control 须保留（list_agents 由它注册）"
    )


def test_preset_tool_subagent_enables_model_selection(agate_root):
    """`tool-subagent` 须显式开启 `modelSelection: true` 与 `modelDiscovery: true`，
    确保 DSH 原生 subagent 支持分阶段动态选模（TPV0107 复盘修复）。"""
    rows = _load_rows(agate_root)
    delegation = next(p for p in rows if p.get("id") == "delegation")
    subagent_row = next(c for c in delegation["config"] if c.get("id") == "tool-subagent")
    cfg = subagent_row.get("config", {})
    assert cfg.get("modelSelection") is True, f"tool-subagent 缺 modelSelection: true（实际 {cfg!r}）"
    assert cfg.get("modelDiscovery") is True, f"tool-subagent 缺 modelDiscovery: true（实际 {cfg!r}）"
