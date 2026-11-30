# 协议-脚本对齐评审：`a218ea4f`（inject-card 错误归因 + judge 零挑验澄清）

- **审查对象**：`a218ea4f` `fix(inject-card): 不再把 next-card 的失败原因压成「输出为空」`
- **分支**：`fix/inject-card-error-masking`（`git log origin/main..HEAD` 仅此 1 个 commit，未推送）
- **改动面**：3 文件 +84/−8（`judge.md` +5、`agate-inject-card.py` +38/−8、测试 +49）
- **评审方式**：只读；改前/改后差分用 `git show a218ea4f^:…` 取旧文件到 `mktemp -d`，未 stash/checkout
- **留痕**：`docs/reviews/agate-alignment-2026-11-30-INJECT-CARD-01.progress.md`

## 总判定：**MISALIGNED**

缺陷 A 的判断和主体修法**成立且有 ADR 支撑**；但本批有 **2 项必修**（提交卫生类，非判据错误）
和 **1 项对第 4 问结论的实质修正**（作者与 lead 的自查都只验到了拦截面的一半）。

| # | 项 | 结论 |
|---|---|---|
| A1 文档→脚本 | ALIGNED |
| A2 脚本→文档 | **MISALIGNED**（模块 docstring 未同步，见 M-2） |
| A3 一致性连锁 / 反向传播 | **MISALIGNED**（`agate-dispatch.py` 同款未修，见 M-1） |
| A4 测试覆盖 | ALIGNED（15 passed 独立复现） |
| A4b 既有测试转红 | ALIGNED（空清单，实测证明） |
| A5 下游影响 + 文档传播 | **MISALIGNED**（CHANGELOG 未改，见 M-3） |
| A6 锚点表 | ALIGNED（无新增脚本/规则，CHECK 9 不动） |
| A7 设计原则一致性 | ALIGNED（ADR-015「归因错方向」直接支撑） |
| A8 声称-命令绑定 | 1 处偏强、1 处未给命令（见 §A8） |

---

## 一、缺陷 A 是否真实存在 → **成立**

旧版（`git show a218ea4f^:agate/scripts/agate-inject-card.py`，跑在临时目录）：

```
$ old-inject.py P6.5 <task>  →  GATE: agate-next-card.py P6.5 输出为空        rc=1
$ old-inject.py P99  <task>  →  GATE: agate-next-card.py P99  输出为空        rc=1
```

`agate-next-card.py` 直测（`subprocess` 分抓三通道）：

```
P6.5 → rc=2  stdout=''  stderr="GATE: phase 'P6.5' 不在 P0-P8 范围内"
P99  → rc=2  stdout=''  stderr="GATE: phase 'P99' 不在 P0-P8 范围内"
```

**判据成立**：两条提示的*原因部分*被抹成同一句，而 next-card 早已给出精确 stderr
（源：`agate/scripts/agate-next-card.py:160-162`）。

⚠️ **A8 精度**：commit message 写「得到**完全相同**的提示」——字面上两行仍差 phase 名
（`P6.5` vs `P99`），「完全相同」严格说不成立，准确表述是「**原因部分完全相同**」。
这属措辞精度，不是判据错误，但按 A8「无法给出命令的声称应删除」的精神应改准。

---

## 二、修法是否恰当 → **恰当**，有仓内先例，但区分不完备

### 2.1 `(content, reason)` 二元组 vs 保持 `None`

**优于 `None`**，理由三条：

1. **仓内已有同范式**：`agate/scripts/agate_common.py:1934-1956` 的 `resolve_evidence`
   早就返回 `(None, reason)`，且 reason 文案同样是「缺什么 + fail-closed 说明」。
   本次不是新发明，是与既有风格对齐。
2. **更简单的做法（返回带原因的异常 / 让 next-card 直接 stderr 透传）都被忽略了**——
   但两者各有硬伤：抛异常会让 `main()` 的 `if not card_content` 结构失效（还要新增
   try 块）；直接透传 stderr 则丢失「是哪个阶段」的上下文。**二元组是本场景的最简解**，
   且不改变 exit code 契约（仍全 rc=1）。未发现被忽略的更简方案。
3. **转达 stderr 首行**（`:76-78`）保留了 next-card 的一手信息，比自造文案更不易漂移。

### 2.2 三类失败的区分是否完整 → **不完备，但第四类不可达（不判缺陷）**

作者声称区分「脚本不存在 / 返回码非零 / 输出为空」三类。实测存在**第四类：返回码 0 但输出只有空白**：

```python
content = (proc.stdout or "").rstrip("\n")   # :79  rstrip("\n") 不剥空格/制表
if not content:                               # :80  "   " 是 truthy ⇒ 不触发
```

实测（假 AGATE_ROOT + 假 next-card 只写 `"   \n\n"`）：

```
$ agate-inject-card.py P6 <task>  →  AGATE_CARD 已注入: P6-dispatch-context-verifier.md   rc=0
$ od -c <dc 块内>                 →  两个空格被当作卡片写进 AGATE_CARD 块
```

**但按本仓三问 Q1（有真实使用面吗）不过**：`agate-next-card.py:184-187` 无论卡片正文是否为空，
**都会先写 header**（`## 当前阶段卡片：{phase}` + 路径 + `---`），故真实链路上 stdout 永不为纯空白。
只有替换/伪造 next-card 才可达 ⇒ **构造性输入，不判缺陷，不要求改**。

**建议（非必修）**：既然 commit message 用了「三类失败」这个封闭表述，把 `:80` 的判据从
`if not content` 收紧为 `if not content.strip()` 可一并消掉这个边界，成本 1 行 + 1 用例；
或把 commit message 改成「三类失败」→「主要失败形态」。**两者任选其一即可，不构成阻断**。

---

## 三、P6.5 专门提示是否正确 → **事实正确，触发条件偏宽 + 措辞有一处误导风险**

### 3.1 「P6.5 不是独立 phase、无独立阶段卡片」→ **实测为真**

| 断言 | 权威源 | 实测 |
|---|---|---|
| 非独立 phase 值 | `agate/rules/phases.yaml:126`（注释原文）、`:129`（「非独立转移边 → 不写 next/retreat」）、`:142-145`（`gate_subphase: {hosted_on: P6, forward_to: P7, needs_revision_to: P6}`） | ✅ |
| phase 字段保持 P6 直至 P7 | `agate/state-machine.md:74-78` | ✅ |
| 无独立阶段卡片 | `ls agate/phase-cards/` = P0..P8 九个，**无 P6.5-*.md** | ✅ |
| judge 派发直接读 `judge.md` | `dispatch-protocol.md:418` 要求 P6.5 派发含 AGATE_CARD 注入 | ⚠️ 见下 |

`judge.md` 路径核实：20 个真实 `P6.5-dispatch-context-judge.md` 中 **5 个无 START/END 块、
13 个块内为空、仅 2 个有手写文字**（TAG0026 / TAG0034）。其中 TAG0034 的便条几乎就是本次新提示的原文
（「P6.5 是 P6 的子阶段，无独立阶段卡片。阶段规范见 …P6-acceptance.md … + judge.md」）。
⇒ **新提示把一条实践知识从「某任务的手写便条」升为工具输出，方向正确。**

### 3.2 两个问题（一个必修级、一个建议级）

**(a) 触发条件不看 reason** ——`agate/scripts/agate-inject-card.py:98`：

```python
if phase.strip() == "P6.5":          # 只看 phase，不看 reason
```

实测：`AGATE_ROOT` 指向**残缺安装**（无 `next-card.py`）时，`P6.5` 依然打印该提示：

```
GATE: 无法取到 P6.5 阶段卡片——agate-next-card.py 不存在（/tmp/…/scripts/agate-next-card.py）
  提示：P6.5 是挂载于 P6→P7 转移的**强门槛子阶段**…
```

「安装破损」被解释成「设计如此，跳过即可」——**与本次要修的缺陷 A 是同一种病**
（把环境错误归因成协议设计）。触发条件应限制为 `"不在 P0-P8 范围内" in reason`（即 rc=2 语义）。

**(b) 措辞缺一句「P6.5 仍强制」**——现文案：

> 提示：P6.5 是挂载于 P6→P7 转移的**强门槛子阶段**，不是独立 phase，没有独立阶段卡片
> （judge 派发直接读 judge.md 角色定义即可）。

「没有独立阶段卡片」+「judge 派发直接读 judge.md」两句并列，**读者可能得出「P6.5 可以不派 judge」**
——恰恰是 TPV0107 那次误判的方向。既有条文其实是硬门槛
（`phases.yaml:139` `check-gate.py P6.5`、`phase-cards/P6-acceptance.md`「P6.5 judge 复核（强制，所有任务）」），
**没有冲突但也没被提示兜住**。建议补半句：
「——但 P6.5 judge 复核**仍是强制门槛**（`check-gate.py P6.5`），无卡片≠无门槛。」

判级：这是「呈现」层的措辞（三问 Q2），按仓规**不作为 MISALIGNED、不因它开新一轮**；
与 (a) 合并成一次修改即可，不必单独返工。

---

## 四、问题 B 的判断是否成立 → **(a) 成立但有重要边界；(b) 作者结论**成立**但依据表述过强；(c) 有冲突隐患**

### (a) `check-judge-verdict.py` 的零挑验校验能否拦住「judge 只给 5 条结论」→ **能，拦的是「条数」**

代码位置（`agate/scripts/check-judge-verdict.py`）：

| 行 | 判据 |
|---|---|
| `:586-588` | `criteria_total != len(p1_ids)` → exit 1 |
| `:591-597` | 结论编号集 `!=` P1 BDD 全集 → exit 1（文案含「零挑验违约」） |
| `:599-601` | `len(concl_ids) != criteria_total` → exit 1 |
| `:547-566` | 非 legacy 时 `concl_ids` 由 frontmatter `criteria` 的 bdd 字段现算 |
| `:622-624` | 非 legacy 时 `concl_refs = v_evidence`——**正文结论行不参与证据核对** |
| `:336-343` | md5 去重只拒绝「同内容的不同文件」，**不拒绝同一文件被多条结论复用** |

实测矩阵（构造任务目录：P1 含 23 条 `#### BDD-NN:`，`P6-evidence/e1..e23.json`）：

| 场景 | rc | 说明 |
|---|---|---|
| A legacy：header 23 + 正文只 5 条结论 | **1** | `结论编号集([1,2,3,4,5]) != P1 BDD 全集([1..23])——零挑验违约` |
| B legacy：`criteria_total: 5` | **1** | `criteria_total(5) != P1 BDD 标题数(23)` |
| C legacy：23 条结论齐 | 0 | 通过 |
| D 非 legacy：`criteria` 只 5 行 | **1** | `criteria_total(5) != P1 BDD 标题数(23)` |
| E 非 legacy：`criteria` 23 行 + 正文只 5 条结论行 | **0** | 通过（正文行不参与核对） |
| F 非 legacy：`criteria` 23 行 + 正文**零**结论行 | **0** | 通过 |
| G legacy：23 条结论，全部引 e1..e5 循环复用 | **0** | 通过 |
| H 非 legacy：同上 | **0** | 通过 |
| I legacy：23 条结论 + `verdict_evidence` **只列 5 项** | **0** | 通过（realpath 集合差为空） |

**⇒ 精确结论**：零挑验的机械面覆盖「**结论条数 / 编号集 / 清单是否少列**」，
**不覆盖「实跑深度」**——judge 完全可以写满 23 条结论、每条引同一份 5 个证据文件之一，
gate 仍 exit 0（G/H/I）。**「只实跑 5 条、其余照抄」在 launch 侧不可机械识别。**

### (b) 那「不加新判据」对不对 → **对**（按本仓三问）

- 作者说「结果侧的挑验已由 `criteria_total == P1 BDD 数` 机械拦住，judge 产出不全必然 exit 1」
  —— 就**「产出不全」**这一面**实测成立**（A/B/D 行）。
- 但它**不能**推出「派发单要求抽查 5 条」这件事无害：若 judge 照字面只实跑 5 条，产出仍是 23 条
  （其余照抄既有证据），gate 全绿（G 行）。故作者的「过程侧浪费一轮」这个定性**低估了**实际风险面。
- **尽管如此，「不加新判据」依然是对的**：要机械识别「实跑深度」需要记录 judge 的执行命令并比对
  ——本仓从无此机制，且 ADR-015 会判为「要求型规则（手段 ③）」，成本远高于收益
  （对照 RM-AG0117 的教训：一条呈现类判据耗 310 行 + 421 行测试 + 3 轮评审）。
  **判据该放在「派发单不得写抽查要求」这条规范上（手段 ③ 的极小化用法：一句角色条文）**
  ——作者正是这么做的，位置正确。
- **⇒ 但 commit message 的依据表述需修正**：不应写「挑验已由 `criteria_total == P1 BDD 数` 机械拦住」
  （暗示深度也被拦住），应写「**产出条数**已被机械拦住；**实跑深度**无法机械判定，
  故本条只做过程侧规范，不新增判据」。

### (c) `judge.md` 的补充是否与既有条文冲突 → **无直接冲突，有 1 处需要收紧**

新增条文（`agate/assets/review-roles/judge.md:15-19`）：

> ⚠️ **派发单不得指定「抽查 N 条」或给出「建议优先看这几条」的清单**…
> 若收到此类指令：**照旧全量重验**，并在返回中说明「派发单含抽查要求，已按协议全量执行」。

逐条核：

| 既有条文 | 是否冲突 |
|---|---|
| `:14`「挑验（只验部分）即违规」 | 不冲突，是**同向加强**（把「不得挑验」延伸到「不得被要求挑验」） |
| `:16`（新）「本轮曾出现…」 | 与 `:14` 同层，不冲突 |
| `:10`「只审不写」定位 | 不冲突，但**值得注意**：新条文要求 judge「在返回中说明…已按协议全量执行」，
  这是一句**给主 Agent 的元信息**，不违背「只审不写」（不写代码/不改进程）。可接受。 |
| `:14` 末句「`check-judge-verdict.py` 机械拦截（BDD-3）」 | 新条文 `:19` 说「结果侧的挑验已由 `check-judge-verdict.py` 拦住」
  ——**这正是 (b) 指出的过强表述**，在同一处被复述了一遍。建议改为「**产出条数**已被拦住」。 |

**措辞清晰度**：`「派发单不得指定…」` 的主语是「派发单」，但 judge 收到的是 dispatch-context
（`P6.5-dispatch-context-judge.md`）——两者在本文档其它位置是同义的（`:22-23` 用「dispatch-context」）。
**建议统一为「派发单（dispatch-context）」**，避免读者以为是另一份文件。

**位置问题**：这条是**给主 Agent 的约束**，却写在 **judge 的角色定义**里。judge 能做的只有「不服从」；
真正的约束对象（主 Agent）读的是 `P6-acceptance.md` 卡片 / `dispatch-protocol.md:406-420` 的 P6.5 派发流程。
放这里**有效但非最优**（judge 读到后只能被动纠正）。建议**同时**在
`phase-cards/P6-acceptance.md` 的「P6.5 judge 复核」节或 `dispatch-protocol.md` P6.5 派发流程加一句。
**判级：建议，不阻断**（三问 Q2 呈现层）。

---

## 五、A4b：既有测试转红 + 夹具更新清单 → **空清单（实测证明）**

- `timeout 900 python3 -m pytest agate/tests/unit/test_agate_inject_card.py -q` → **15 passed in 2.45s**
  （独立复现，无 skip/xfail）——**作者声称的 15 passed 属实**。
- 既有 12 个用例（`git show a218ea4f^:… | grep -n "def test_"`）的断言逐条看：
  - `test_icb_4`：`rc==1` + `"不存在" in output`（走 `:104` 的 dispatch-context 分支，未触及新文案）
  - `test_icb_5` / `test_icb_6`：仅 `rc==1`
  - `test_icb_8` / `test_icb_missing_1`：`"未找到"` 或 `"占位符"`
  - `test_rm_ag0104`：`"个 dispatch-context 注入失败"`
  - **无一条断言旧文案「输出为空」**（旧文件 `grep -c 输出为空` = **0**）⇒ 消息格式变更**不可能**打红既有用例。
    唯一引用该串的是新增 `test_icb_9`，且断言是 `not in`。
- **需更新的夹具：无**。新增 3 用例复用既有 `_run_inject` / `tmp_path`，未改 `conftest.py`。
- 相关面补跑：`pytest agate/tests/unit/test_card_render.py -q` → **4 passed**（该文件也调 inject-card）。
- 静态：`ruff check` 两文件 → `All checks passed!`；
  `check-protocol-consistency.py` → 末尾「仅有 440 个 WARNING，无 ERROR」，exit 0。

---

## 六、A8：声称-命令绑定

| # | 声称（commit message 原文） | 产出命令 | 结论 |
|---|---|---|---|
| 1 | 「`P6.5` 与 `P99` 得到**完全相同**的提示」 | `old-inject.py P6.5 \| P99`（旧版取自 `git show a218ea4f^:…`） | **偏强**：原因部分相同，完整行号仍差 phase 名。建议改「原因部分完全相同」 |
| 2 | 「next-card 对两者都 `rc=2` 且 stderr 有精确原因」 | `python3 -c "subprocess.run([sys.executable,'agate/scripts/agate-next-card.py',ph],capture_output=True)"` | ✅ 实测 rc=2，stderr 各含 phase 名 |
| 3 | 「`phases.yaml:126`：P6.5 是挂载于 P6→P7 的强门槛子阶段」 | `grep -n "P6.5" agate/rules/phases.yaml` | ✅ 行号与原文均准确 |
| 4 | 「`judge.md:14`『挑验即违规』」 | `sed -n 14p agate/assets/review-roles/judge.md` | ✅ 准确 |
| 5 | 「`judge.md:10`『只审不写』」 | `sed -n 10p …` | ✅ 准确 |
| 6 | 「`criteria_total == P1 BDD 数` 拦住挑验」 | 构造 23-BDD 任务 + 5 条结论 verdict → `check-judge-verdict.py` | **部分成立**：拦「条数」，**不拦「实跑深度」**（G/H/I 行）。表述需限定 |
| 7 | 「test_agate_inject_card.py **15 passed**」 | `pytest agate/tests/unit/test_agate_inject_card.py -q` | ✅ 15 passed |
| 8 | 「ruff 全绿」 | `~/.venvs/agate-dev/bin/ruff check <2 files>` | ✅ All checks passed |
| 9 | 「consistency **0 ERROR**」 | `python3 agate/scripts/check-protocol-consistency.py` | ✅ 无 ERROR（440 WARNING 全为冻结文件） |
| 10 | 「全量 **3082 passed + 2 failed**（缺 opencode/codex CLI）」 | `pytest agate/tests --collect-only -q` | **未给命令**。实测收集 **3087**（与 `count-tests.sh` 同口径），3082+2=3084 ≠ 3087（差 3 为选择性/环境跳过）。**数字大体一致但无产出命令**，按 A8 应补命令或注明口径 |
| 11 | 「变异验证：改回『输出为空』→ `test_icb_9` 转红」 | 未给命令 | **未验证**（我只读，不做变异改动；作者称已做）。`test_icb_9` 的断言 `"输出为空" not in output` 确实会因回退而红，**逻辑上成立** |

---

## 七、遗漏的同类问题（第 7 问 grep 结果）

grep 面：`agate/scripts/*.py`，形态 (i) `return None` 前紧邻
`returncode != 0` / `except OSError` / `not os.path.isfile`；(ii) 文案含 `为空或` / `或不可用` / `或不存在`。

**1 处值得修（M-1）：`agate/scripts/agate-dispatch.py`**

`_next_card_content()`（`:71-89`）与修复前的 inject-card **逐字同款**——三个 `return None`，
调用方 `:334` 统一报 `agate-dispatch.py: agate-next-card.py {phase} 输出为空或不可用`。

可达性实测：

| 场景 | 结果 |
|---|---|
| `agate-dispatch.py P6.5 …` / `P99 …` | 在 `:282` 被前置拦成 `phase 'P6.5' 不在 P1-P8 范围内`（`_PHASES=(P1..P8)` 不含 P6.5）⇒ **这两例不可达** |
| 假 AGATE_ROOT 删 `phase-cards/P6-acceptance.md` → `agate-dispatch.py P6 …` | **可达**：报 `输出为空或不可用`，而真实原因是 `阶段卡片文件不存在: …/P6-acceptance.md`。同场景 `inject-card.py` 已能转达该路径 |

⇒ **同类缺陷仍在，只是入口更窄**。「卡片文件缺失/安装损坏」被说成「输出为空」，
归因方向错误与缺陷 A 同型（ADR-015「归因错方向」）。修法可直接照抄本次（同函数名、同 CLI、同二元组）。

**其余命中，判为不需修**：

| 位置 | 为何不修 |
|---|---|
| `pre-commit-gate.py:263-273` `_expected_card_hash` | `rc!=0 or not out → None` 只降级 hash 校验（fail-safe），不产出误导性文案 |
| `agate-next.py:150`、`agate-advance.py:107` | 返回值语义是「不在 git 仓库」，不是错误提示 |
| `agate_common.py:264/281/585/590/620/625` | 读文件失败 → None，调用方另有「文件不存在」提示，未压平 |
| `check-p6-provenance.py:517`「P6-evidence/ 为空或不存在」 | 两因都在同一句里点名，读者可自判；纯呈现（三问 Q2） |
| `agate-debt-check.py:140`「为空或无已知键」 | 同上 |

**反例（无需改）**：`agate_common.py:1934-1956` 已是 `(None, reason)` 范式，是本次修法的正面先例。

---

## 八、A7 设计原则一致性 → **ALIGNED**

- **ADR-015**（`agate/adr.md:589-660`）把「实质」定义为「**静默漏检 / 归因错方向 / 判据分叉**」，
  并明确「必须拦，且优先用机械判据」。本次缺陷（参数错误被说成「没有卡片」）**正落在「归因错方向」**。
- ADR-015 的手段表：修 A 属 **手段 ②「让错误可见」**（转达真实原因），优先级正确
  （① 让错误不可能 → 做不到，next-card 的 stderr 必须在 inject-card 侧转达）。
- `adr.md:624` 的举例「`fetch` 失败被吞 → 用户去查版本号」与本次**同型**。
- 问题 B 的「不加新判据」也**符合 ADR-015**：新增判据去管「派发单措辞」属手段 ③（要求人做对），
  且无法机械判定 ⇒ 不加是对的。
- **未发现任何 ADR 与本次改动冲突**。也不建议为此新增 ADR——ADR-015 已覆盖，
  新增只会复述（与 Q2 呈现层同理）。
- A7 结论按角色定义只有 **ALIGNED / NEEDS_HUMAN_REVIEW** 两档 ⇒ 本项 **ALIGNED**。

---

## 九、必修项清单

| # | 位置 | 问题 | 修法 |
|---|---|---|---|
| **M-1** | `agate/scripts/agate-dispatch.py:71-89` + `:334` | 同款「把不同失败压成同一句」，且「卡片文件缺失」可达（实测） | 照抄本次修法：`_next_card_content()` 返回 `(content, reason)`，`:334` 改报 `无法取到 {phase} 阶段卡片——{reason}`。补 1 条用例（删 phase-cards 文件 → 断言转达真实路径） |
| **M-2** | `agate/scripts/agate-inject-card.py:15-16` | 模块 docstring 仍写 `exit 1 = … agate-next-card.py 不可用或输出为空`，与新行为不一致（A2 失配） | 改为 `exit 1 = 参数缺失 / 无法取到阶段卡片（原因见 stderr：脚本缺失 / exit N / 输出为空）/ …` |
| **M-3** | 提交信息 | ① 缺 `self-gate-review:` / `self-gate-skip:` 留痕（`SELF-GATE.md:9`；对照 `41bb7274`/`edb63b58`/`9f9c12f4`/`60ff46fd` 各含 1 处，本提交 `grep -c` = 0）；② `CHANGELOG.md` 未改（对照 `60ff46fd`/`9f9c12f4`/`c8acd5ff` 同类修复均改） | commit message 补 `self-gate-review: docs/reviews/agate-alignment-review-2026-11-30-INJECT-CARD.md`；CHANGELOG `[Unreleased]` 加一条（inject-card 不再吞掉 next-card 的真实失败原因） |
| **M-4** | `agate/scripts/agate-inject-card.py:98` | P6.5 提示**不看 reason**：安装破损时也说「P6.5 无卡片是设计」（实测） | 条件收紧为 `if phase.strip() == "P6.5" and "不在 P0-P8 范围内" in reason:`，并补 1 条反向用例（残缺安装 → 不得出现「强门槛子阶段」） |

**建议项（不阻断、不单独开轮，可并入 M-4 同批）**：

- **S-1** `agate-inject-card.py:102-104` 提示补半句「但 P6.5 judge 复核仍是强制门槛
  （`check-gate.py P6.5`），无卡片≠无门槛」——防读者得出「可不派 judge」。
- **S-2** `judge.md:19`「结果侧的挑验已由 `check-judge-verdict.py` 拦住」→
  限定为「**产出条数**已被拦住；**实跑深度**无法机械判定」。
- **S-3** `judge.md:15`「派发单」→「派发单（dispatch-context）」统一术语；
  并考虑在 `phase-cards/P6-acceptance.md`「P6.5 judge 复核」节或
  `dispatch-protocol.md:406-420` 同步一句（约束对象是主 Agent，不是 judge）。
- **S-4** `agate-inject-card.py:80` `if not content:` → `if not content.strip():`
  （消掉第五类空白的构造性边界；或改 commit message 的「三类」表述）。

## 十、复审要求

M-1 ~ M-4 修完后**须复审**（M-1 是新的同类缺陷修复，M-4 改判定条件）。
S-1 ~ S-4 属措辞/呈现，可与 M 同批落地，**不因它们单独开新一轮**。
