# 留痕：INJECT-CARD 评审（原始痕迹，不整理）

审查对象：`a218ea4f`（分支 `fix/inject-card-error-masking`，未推送）
仓库：`/home/kity/oclab/agateon`，只读；实验全在 `mktemp -d`。

## 1. 提交面

- `git show a218ea4f --stat` → 3 文件，+84/−8：`agate/assets/review-roles/judge.md`(+5)、
  `agate/scripts/agate-inject-card.py`(+38/−8)、`agate/tests/unit/test_agate_inject_card.py`(+49)。
- `git status --porcelain` 跑前已有他人的 M/?? 项（README/README.zh-CN/agate.config.yaml/
  docs/research/README.md + 5 个 untracked）——**非本次评审引入**，评审结束再核一次。
- `git log origin/main..HEAD --oneline` → 仅 a218ea4f。

## 2. 缺陷 A 复现（改前/改后）

旧版取法：`git show a218ea4f^:agate/scripts/agate-inject-card.py > $D/old-inject.py`（不 stash、不 checkout）。

```
--- OLD P6.5 ---  GATE: agate-next-card.py P6.5 输出为空      old_rc=1
--- OLD P99  ---  GATE: agate-next-card.py P99 输出为空       old_rc=1
--- NEW P6.5 ---  GATE: 无法取到 P6.5 阶段卡片——agate-next-card.py exit 2：GATE: phase 'P6.5' 不在 P0-P8 范围内
                  + 提示：P6.5 是挂载于 P6→P7 转移的**强门槛子阶段**…（judge 派发直接读 judge.md…）
--- NEW P99  ---  GATE: 无法取到 P99 阶段卡片——agate-next-card.py exit 2：GATE: phase 'P99' 不在 P0-P8 范围内
                  （no P6.5 hint）
```

旧版两行**仅差 phase 名** —— commit message 的「完全相同」实指「原因部分完全相同」，表述可接受
（字面不同，判据点=原因被抹平，成立）。

`agate-next-card.py` 直测（subprocess 抓 rc/stdout/stderr）：

```
P6.5 rc=2 stdout='' stderr="GATE: phase 'P6.5' 不在 P0-P8 范围内\n"
P99  rc=2 stdout='' stderr="GATE: phase 'P99' 不在 P0-P8 范围内\n"
P6   rc=0 stdout='## 当前阶段卡片：P6 …'（全卡）
```

断言成立：两者 rc 同为 2、stderr 同形（仅 phase 名不同）。`agate-next-card.py:160-162` 是源。

## 3. 第四类失败：只有空白字符

- 注入脚本现在的判据是 `content = (proc.stdout or "").rstrip("\n")` + `if not content`（:79-81）。
- `rstrip("\n")` **不剥空格/制表** ⇒ stdout 为 `"   \n\n"` 时 content=`"   "`，**truthy**。
- 实测（假 AGATE_ROOT + 假 next-card 只写 `"   \n\n"`）：
  `AGATE_CARD 已注入: P6-dispatch-context-verifier.md`，`rc=0`，块内容 = 两个空格（od 确认）。
- **可达性**：`agate-next-card.py:184-187` 无论卡片是否为空都先写 header
  （`## 当前阶段卡片：{phase}` + 路径 + `---`），故真实路径下 stdout 永不为空白。
  仅当有人替换/伪造 next-card 才可达 ⇒ 三问 Q1 不过（无真实使用面）⇒ **不判缺陷**。
  仅记录：commit message「区分三类失败」的完备性声称在此点上偏强。

## 4. P6.5 专门提示的事实核验

- `agate/rules/phases.yaml:126`：`# 注：P6.5 是挂载于 P6→P7 转移的强门槛子阶段，不是与 P0-P8 平级的独立 phase 值`
- 同文件 `:132-146`：`- id: P6.5` + `gate_subphase: {hosted_on: P6, forward_to: P7, needs_revision_to: P6}`，
  且注释 `:129` 明写「P6.5 非独立转移边 → 不写 next/retreat」。
- `agate/state-machine.md:74-78`：同口径（phase 保持 P6 直至 P7）。
- `agate/phase-cards/` 实际文件列表 = P0..P8 九个，**无 P6.5-*.md** ⇒「无独立阶段卡片」为真。
- 「judge 派发直接读 judge.md」：`dispatch-protocol.md:418` 确写 P6.5 派发走
  「白名单输入 + AGATE_CARD 注入」，而 20 个真实 `P6.5-dispatch-context-judge.md` 实测分布为：
  **5 个无 START/END 块**、**13 个块内为空**（如 TAG0051:80-81、TAG0033:126-127）、
  **2 个块内有手写文字**（TAG0026:「（当前阶段卡片由 agate-inject-card.py 自动注入，此处省略）」；
  TAG0034:「P6.5 是 P6 的子阶段，无独立阶段卡片。阶段规范见 …P6-acceptance.md … + judge.md」）。
  ⇒ 实践上 P6.5 卡片注入基本是 no-op（13+5=18/20 等于没卡片），且 TAG0034 那行**与本次新提示同义**
  ⇒ 新提示把这条实践知识从「某个任务的手写便条」升为工具输出，方向正确。
  ⚠️ 附带发现（非本次改动引入）：那 2 处手写块违反 `dispatch-protocol.md:373`「禁止手写 AGATE_CARD 内容」。
- **提示触发条件太宽**：实测 AGATE_ROOT 指向残缺安装（无 next-card.py）时，
  `P6.5` 仍打印该提示（`agate-inject-card.py:98` 只判 `phase.strip() == "P6.5"`，不看 reason）。
- 措辞风险：「没有独立阶段卡片（judge 派发直接读 judge.md 角色定义即可）」未同时声明
  「P6.5 judge 仍强制」。既有条文 `phase-cards/P6-acceptance.md` 的
  `check-gate.py P6.5` 门槛 + `phases.yaml:139` 仍在，未与之冲突，但读者可能据此跳过 judge。

## 5. 第 4 问：check-judge-verdict.py 的零挑验

代码位置（`agate/scripts/check-judge-verdict.py`）：

- `:547-566` 非 legacy：`criteria_total = len(criteria)`；`derived_concl_ids` 由 criteria 的 bdd 字段现算。
- `:586-588` `criteria_total != len(p1_ids)` → exit 1。
- `:591-597` 结论编号集 `!=` P1 全集 → exit 1（文案含「零挑验违约」）。
- `:599-601` `len(concl_ids) != criteria_total` → exit 1。
- `:622-624` 非 legacy 时 `concl_refs = [str(r) for r in v_evidence]`
  —— **正文结论行不参与证据对称核对**；legacy 才逐行 `extract_conclusion_refs`。

实测（构造任务目录，P1 有 23 条 `#### BDD-NN:`，P6-evidence/e1..e23.json）：

| 场景 | rc | stderr |
|---|---|---|
| A legacy：header 23 + 正文 5 条结论 | 1 | `结论编号集([1,2,3,4,5]) != P1 BDD 全集([1..23])——零挑验违约` |
| B legacy：header `criteria_total: 5` | 1 | `criteria_total(5) != P1 BDD 标题数(23)` |
| C legacy：23 条结论齐 | 0 | `校验通过（status=passed, criteria 23/23）` |
| D 非 legacy：`criteria` 只有 5 行 | 1 | `criteria_total(5) != P1 BDD 标题数(23)` |
| E 非 legacy：`criteria` 23 行，正文只 5 条结论行 | **0** | 通过 |
| F 非 legacy：`criteria` 23 行，正文**零**结论行 | **0** | 通过 |
| G legacy：23 条结论，但只用 5 个证据文件循环引用 | **0** | 通过 |
| H 非 legacy：同上循环引用 | **0** | 通过 |
| I legacy：23 条结论 + `verdict_evidence` **只列 5 项** | **0** | 通过（**与我的预判相反，见下**） |

I 行更正：我原先预判「清单只列 5 项会被 `evidence_not_referenced`/`refs_not_in_evidence` 拦」——
**实测 rc=0，预判错误**。原因在 `:348-364` 的实现：两侧都先 `resolve_evidence` 成 realpath
再取集合差，5 个物理文件在两侧是**同一组 realpath** ⇒ `ref_set - concl_set` 与
`concl_set - ref_set` 均为空 ⇒ 对称检查全过。md5 去重（`:336-343`）只拒绝**同内容的不同文件**，
不拒绝**同一文件被多条结论复用**。

⇒ 结论（进入第 4 问 (b)）：零挑验的**机械拦截面只覆盖「结论条数 / 编号集」**，
**不覆盖「实跑深度」**——judge 完全可以写 23 条结论、每条都引同一份 5 个证据文件之一，
gate 仍 exit 0。「至少亲自实跑抽查 5 条」若真按字面执行（只实跑 5 条、其余照抄/推断），
launch 侧无法机械识别。


⇒ (a) 成立但有边界：**「产出条数不全」被拦**（A/B/D）；**「只实跑了 5 条」不被拦**
（G/H：23 条结论全部只引 e1..e5，md5 互异检查只拒绝**内容相同**的不同文件，
同一文件被多条结论引用不违规）。E/F 说明非 legacy 下正文结论行完全不参与校验。
当前 44 个任务里仅 1 个非 legacy（`head -1 gate-events.jsonl | grep task_created` 计数）⇒ 主流面仍是 legacy（拦得较严）。

## 6. 第 5 问 / A4b：既有测试

- `timeout 900 python3 -m pytest agate/tests/unit/test_agate_inject_card.py -q` → **15 passed in 2.45s**（独立复现，无 xfail/skip）。
- 旧文件 12 个用例（`git show a218ea4f^:… | grep -n "def test_"`），逐个看断言：
  `test_icb_4` 断 rc=1 + `"不存在"`；`test_icb_5/6` 只断 rc=1；`test_icb_8`/`test_icb_missing_1` 断
  `"未找到"` 或 `"占位符"`；`test_rm_ag0104` 断 `"个 dispatch-context 注入失败"`。
  **无一条断言旧文案「输出为空」**（`grep -c 输出为空` 旧文件 = 0）⇒ 消息格式变更不会打红既有用例。
  唯一引用 `"输出为空"` 的是新增 `test_icb_9`（断言其 `not in`）。
- 相关文件补跑：`pytest agate/tests/unit/test_card_render.py -q` → 4 passed。
- `pytest agate/tests --collect-only -q` → `3087 tests collected`
  （`count-tests.sh` 同口径报 3087）；commit 声称的全量 3082 passed + 2 failed 与此一致（3082+2=3084 收集-执行差 3，属选择性/环境跳过，未全量实跑——按纪律不跑）。

## 7. 静态与一致性

- `~/.venvs/agate-dev/bin/ruff check agate/scripts/agate-inject-card.py agate/tests/unit/test_agate_inject_card.py` → `All checks passed!`
- `timeout 300 python3 agate/scripts/check-protocol-consistency.py` → 末尾「仅有 440 个 WARNING，无 ERROR」，exit 0（440 全为冻结文件）。

## 8. 第 7 问：同类「把不同失败压成同一句」的扫描

grep 面：`agate/scripts/*.py`，两组形态
（i）`return None` 前紧邻 `returncode != 0` / `except OSError` / `not os.path.isfile`；
（ii）文案含 `为空或` / `或不可用` / `或不存在`。

命中并逐条判读：

| 位置 | 形态 | 判定 |
|---|---|---|
| `agate/scripts/agate-dispatch.py:71-89` + `:334` | `_next_card_content()` **与修复前 inject-card 逐字同款**（三个 `return None`），调用方统一报 `agate-next-card.py {phase} 输出为空或不可用` | **同款、且是同一 CLI 的兄弟调用方**。实测：`agate-dispatch.py P6.5 …` / `P99 …` 都在 :282 被前置拦成 `phase 'P6.5' 不在 P1-P8 范围内`（P6.5 未入 `_PHASES=(P1..P8)`），故这两例不可达；**但**「卡片文件缺失」可达：假 AGATE_ROOT 删 `phase-cards/P6-acceptance.md` → `agate-dispatch.py P6` 报 `输出为空或不可用`，而 next-card 真实 stderr 是 `阶段卡片文件不存在: …/P6-acceptance.md`、`inject-card.py` 同场景已能转达该路径 ⇒ **同类缺陷仍在，只是入口更窄** |
| `agate/scripts/pre-commit-gate.py:263-273` `_expected_card_hash` | `rc != 0 or not out → None` | 不报文案，只降级 hash 校验；不可用=静默，但这是既有 fail-safe 设计，非「误导归因」 |
| `agate/scripts/agate-next.py:150`、`agate-advance.py:107` | `git rev-parse` 失败 → None | 返回值语义是「无仓库」，非错误提示，OK |
| `agate/scripts/agate_common.py:1934-1956` | `(None, reason)` 二元组 | **已是二元组先例**——本次修法与仓内既有范式一致，非新发明 |
| `agate/scripts/check-p6-provenance.py:517` | 「P6-evidence/ 为空或不存在」 | 两因（空 / 不存在）合并，但都在同一句里点名，读者可自行判；影响仅措辞 → 非实质 |
| `agate/scripts/agate-debt-check.py:140` | `evidence[{i}] 为空或无已知键` | 同上，非实质 |
| `agate/scripts/agate_common.py:264/281/585/590/620/625` | 读文件失败 → None | 调用方另有「文件不存在」提示，非压平 |

⇒ 值得修的只有 **`agate-dispatch.py`** 一处（同主题、同函数名、同 CLI）。

## 9. 第 8 问：ADR 一致性

- `agate/adr.md:589-660` **ADR-015（实质/非实质）**：实质 = 「静默漏检 / **归因错方向** / 判据分叉」
  ⇒ 本次缺陷（把参数错误说成「没有卡片」）正落在「归因错方向」⇒ **修 A 有 ADR 支撑**。
- 同条手段表：① 让错误不可能 ② 让错误可见 ③ 要求人做对。
  修 A 属 ②（转达真实原因）⇒ 优先级正确。
- `agate/adr.md:624` 举例里已有「`fetch` 失败被吞 → 用户去查版本号」同型先例。
- **无**既有 ADR 与本次修法冲突；也没有专门讲「错误信息须转达真实原因」的独立 ADR
  （ADR-015 是最近的支撑，属推论而非直述）。评审建议：不必为此新增 ADR（三问 Q2 偏呈现/属既有 ADR 覆盖）。

## 10. 提交卫生（评审中确认的缺项）

- `git log -1 --format=%B a218ea4f | grep "self-gate"` → **无命中**（rc=1）。
- 对照近 12 个改 `agate/` 的提交：`41bb7274` / `edb63b58` / `9f9c12f4` / `60ff46fd` **各含 1 处** `self-gate-*:`。
- `SELF-GATE.md:9` 要求触发面提交写 `self-gate-review:` 或 `self-gate-skip:`
  （hook 仅 WARNING 不拦截，但 CI 判据 `test_tag0051_self_gate.py` BDD-22 按同口径判）。
- 触发面判定：`agate/scripts/*.py` + `agate/**/*.md` 均在触发面内
  （`SELF-GATE.md` 的 grep 片段自测可证）。
- `CHANGELOG.md` **未改**（stat 只有 3 文件）。对照 `60ff46fd`/`9f9c12f4`/`c8acd5ff` 同类修复均改了 CHANGELOG。
- `agate/scripts/agate-inject-card.py:15-16` 的模块 docstring 仍写
  `exit 1 = 参数缺失 / agate-next-card.py 不可用或输出为空`——与新行为（转达真实原因）**不一致**，未同步。

## 11. 收尾核验

- 实验目录 `mktemp -d`（/tmp/tmp.oh5SnMeFOz）→ 已 `rm -rf`。
- 再次 `git status --porcelain` 确认只有评审前既有改动 + 本次两个新增 review 文件。

## 12. 时间线备注

lead 在评审进行到约 30 分钟时通知「已自行完成关键核验并提交、不必继续」，并要求把未发出的发现
直接 send_message。本节据此记录：本次评审的 1-9 项均已在通知**之前**完成实测，结论独立于 lead 的
自查（lead 的 legacy rc=1 结论与本文 A/B 行一致；本文另补 G/H/E/F 四行边界实测）。
