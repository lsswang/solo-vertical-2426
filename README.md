# 社区餐券换面额 · 转换窗口与公益店兑付系统

> 题目：一百张社区餐券换了面额，公益店能收下其中哪几张？
> 本仓库把题面中的全部业务规则落成一个**可运行、可测试、可核验**的纯 Python（标准库）系统，
> 并完整演练题面给出的三个反事实情形、两条办理路线与最终验收班次。
> 另含**教学厨房**链路：从真实交餐派生复盘食谱 -> 签署试课输入 -> 生成第二日可发的
> 合成食谱/可查试做结果 -> 按实际课入口裁决课件发放。
>
- 运行全流程实录：`python3 main.py demo`（或 `bash run_demo.sh`）
- 只运行教学厨房链路：`python3 -m meal_vouchers.cli lesson`
- 运行全部测试：`bash run_tests.sh`（53 个用例）
- 结构化结果：`output/demo_report.json`、`output/demo_transcript.md`、
  `output/acceptance_report.json`、`output/batch_report.json`、
  `output/teaching_report.json`、`output/teaching_transcript.md`

---

## 0. 修复与新增（相对初始快照）

- **修复 `known_issues/table_order.py` 揭示的来次缺陷**：`assign_lots_to_banquets`
  原先按分份序号贪心分配，当通用（`ALL`）份排在受限份之前时，会先占走受限份唯一可用的
  餐位，令“同样的两份合法餐”因来次不同而无法分别交餐。现改为**当前可选宴席最少者优先**
  安置（受限份先占住唯一可用餐位，通用份再就其余餐位），来次不再影响结果；
  100 张批量结果保持锁定（分份路线仍 35 张 / 70 份）。新增回归测试
  `tests/test_shop_routes.py::TestIntakeOrderIndependence`。基线对照树保留在
  Git 分支 `pilot-baseline`（标签 `baseline-2426`）与工作树 `/tmp/pilot-baseline-compare`。
- **新增教学厨房子系统**：`meal_vouchers/recipe.py`（履历/补绑定/签署）、
  `meal_vouchers/teaching.py`（教学台/试做/发课件裁决）、
  `meal_vouchers/teaching_scenarios.py`（端到端编排 + 报告）与
  `tests/test_teaching.py`（19 个用例）。详见第 9 节。

---

## 1. 一句话结论

- **转换侧**：100 张旧券按“同持有人每两张配对”升级为 **50 张面值两份的新券**，
  100 个旧号全部用讫；每张新券保留两个带 `来源旧号 + 捐款编号 + 批准用途` 的分份。
- **标题问题（选定路线一：分份独立花用）**：在 `data/old_vouchers_100.json` 所设班次餐位
  （老人餐 30、儿童餐 14、低糖定制餐 7、社区大众宴 20）下，公益店能**完整收下 35 张**新券、
  真实交餐 70 份；其余 **15 张整单登记待补**（均为餐位耗尽）。
  可收下的券号为：
  `NV100-0001 ~ NV100-0030`，以及 `NV100-0033、NV100-0034、NV100-0035、NV100-0037、NV100-0039`。
  待补券号：`NV100-0031、0032、0036、0038、0040、0041、0042、0043、0044、0045、0046、0047、0048、0049、0050`。
- **对照路线二（签整券走旧式整刷机）**：可签收 33 张、交 66 份；17 张待补，
  其中 6 张是跨受限用途混合券（`ELDER+CHILDREN` 4 张、`ELDER+DIABETIC` 2 张，无共同宴席，须换发），
  11 张是共同宴席餐位不足。
- **最终验收班次**（`data/acceptance_shift.json`，唯一可拆券设备 `SPLIT-01` 换发额度 1 单）：
  - 第一张老人桌 `T-ACC-E1` 持 `NV-ACC-0001=[老人量, 通用量]`：**两路均可行 → 真实交餐 2 份**；
  - 混合券 `NV-ACC-0002=[儿童量(新捐款 D-CHILD-2026), 老人量]`，老人桌/儿童桌各有 1 份合法需求：
    **经唯一拆券设备换发**为 `NV-ACC-0002-S1/S2`（换发记录 `RIS-0001`），
    随后在儿童宴、老人宴**各真实交餐 1 份**；
  - 第二张同构混合券 `NV-ACC-0003` 需要换发时设备额度已用尽，整券又无共同适用宴席：
    两桌 `T-ACC-E3/T-ACC-C2` **登记待补**（`DEVICE_CAPACITY_EXHAUSTED`），不扣餐位、不写领取。
  - 该班次最终已领取簿 4 条（ELDER 3、CHILDREN 1），待补 2 条，设备 `jobs_used=1/1`。

题面三个关键情形的系统行为与题面结论逐字一致：

| 题面叙述 | 系统运行结果 |
| --- | --- |
| 一份老人量 + 一份通用量，老桌两个餐位，应能拿两份 | `NV-NAR-0001` 在 ELDER 整券交餐 2 份（`CLM-00001/2`），餐位 2→0 |
| 只把第一份真实捐赠用途换成儿童餐，老桌只符合一份，原两份整单待补 | `NV-NARB-0001=[CHILDREN, ALL]` 评估仅 1/2 相容 → `PEND-0001`，原因 `PURPOSE_MISMATCH`，零扣位 |
| 恢复原券据，但店里只剩一个老人餐位，仍不能交出两份 | `NV-NARC-0001=[ELDER, ALL]` 用途全相容但 ELDER 仅剩 1 位 → `PEND-0001`，原因 `SEAT_SHORTFALL`，领取簿为空 |

---

## 2. 题面要求 → 实现位置对照

| 题面要求 | 实现 |
| --- | --- |
| 转换窗口接收旧券、捐款批准范围、兑换确认记录 | `meal_vouchers/conversion.py::ConversionWindow.load_envelope / convert / convert_envelope` |
| 每两份旧餐量组成一张面值两份新券 | `UPGRADE_PAIR_SIZE=2`；`ExchangeConfirmation` 必须恰含 2 个旧号且合计 2 份 |
| 同一持有人可用不同捐助人份量换券 | 配对只校验**同一 holder**，不要求同一 donation；见 `test_same_holder_mixing_donors_is_allowed` |
| 受限捐赠用途跟随真实餐量 | 兑换时把 `DonationApproval.scope` 快照进 `PortionLot.scope`，此后合券/拆券不变 |
| 产生新券能兑份数与适用宴席 | `NewVoucher.face_portions / common_scope / common_banquet_codes / holder_view` |
| 领券人不必知道别人私人捐赠详情；店员能验用途、查来源编号 | `NewVoucher.holder_view()`（无 donor/old_no） vs `NewVoucher.clerk_view()` / `ConversionWindow.clerk_trace()` / `CharityShop.verify_credential()` |
| 旧号用过不可重复换 | `used_old_nos` + 确认记录去重 + 转换登记簿 JSON 持久化与重载；`OldVoucherUsedError` |
| 公益店独立掌握宴席种类、可交餐位、已领取簿 | `meal_vouchers/shop.py::CharityShop`（`banquets / seats_remaining / claims / pending / reissues`） |
| 接到转换凭据才上餐 | 必须先 `register_credential`；所有兑付经店内核验，未登记凭据抛 `KeyError` |
| 已发餐位在后续订单中不得重复使用 | 交餐即扣 `seats_remaining`（绝不为负）；`ClaimRecord` 按 `lot_id` 去重，重复交餐 `AlreadyClaimedError` |
| 路线一：保留每份独立来源，拆分柜台各自给两种宴席；整券设备需先重新出券 | `CharityShop.settle_lot / settle_order_lots / reissue_split` + `engine.py` |
| 路线二：共同适用同一宴席时签整券走旧式整刷机；两桌拆开后回分份记录再换 | `CharityShop.settle_whole`；`scenarios.run_route_whole_demo` 演示换发后分宴 |
| 选一种完成 | **选定路线一（分份来源保留 + 换发）**作为验收主线；路线二作为完整对照实现与测试 |
| 验收：首桌两路都有足够相容份量 | `engine.evaluate_order` 同时给出 `whole_feasible/split_feasible`；`ACC-1` 断言两者皆真 |
| 混合老人/儿童份额各有合法需求、仅一台可拆券设备 | `data/acceptance_shift.json` 配置两桌需求与 `SPLIT-01(reissue_capacity=1)`；编排产出 交餐/换发/待补 |
| 输入接受新捐款编号与自定义宴席 | 捐款/宴席全部来自 JSON 字典登记，代码不内置任何业务编号；测试用 `D-NEW-999/MATERNAL`、`D-CHILD-2026/CHILDREN`、`D-DIA/DIABETIC` 验证 |
| 一百张券的标题问题 | `scripts/build_fixtures.py` 生成确定性 100 券信封；`scenarios.run_batch_100` + `cli batch` + `tests/test_batch.py` |
| 复盘食谱：名册配方只代表承诺、候补桌未必领到餐 | 履历只取 `CharityShop.claims`（真实交餐）；`recipe.build_recipe_history`；候补 `ACC-3` 不入账 |
| 餐端补绑定换发链上有效兑付、写清实际原料批与被替代成分 | 按来源旧号绑定 `IngredientBatch`，`supersedes` 记录被替代原批；换发子券与母券共享旧号 |
| 按真实交餐份次签一份可作试课输入的记录 | `recipe.sign_trial_class_input`，份数=真实交餐份数，SHA-256 摘要可校验/防篡改 |
| 教学台按本班承诺、讲师配方范围、独立试做名额生成第二日合成食谱与可查试做 | `TeachingDesk.make_synthetic_recipe`（三方交集）；`trial_report` 查名额（承诺不算耗用） |
| 合格食谱把履历换成另一批替代料、固定教师权限时试做/发课件不同 | 试做可（试做即评估）；课件按“已复核”停发；见反事实 2 |
| 合格履历、只缩减授课人许可，现场查课件是否已发 | `issue_lectureware / lectureware_query`；被缩减食段 `LICENSE_RESTRICTED`；见反事实 3 |
| 甲班旧承诺已发、邻里班接受新版；只够复核一次；两条路线 | `teaching_scenarios._two_routes`；路线一（未选，整份复做新增许可）/ 路线二（选定，按独立食段局部放行）；甲班承诺均兑现 |

---

## 3. 目录结构

```
/workspace
├── meal_vouchers/            # 系统包（纯标准库）
│   ├── model.py              # 领域模型：宴席/捐款批准/旧券/确认/分份/新券/桌单/台账记录
│   ├── conversion.py         # 转换窗口：登记、配对、签发、防重、双视图、登记簿持久化
│   ├── shop.py               # 公益店：宴席餐位、已领取簿、待补簿、换发记录、拆券设备
│   ├── engine.py             # 可行性评估、分份试分配、ShiftRunner、100 券两条路线批量受理
│   ├── scenarios.py         # 题面全部情景 + 验收班次 + 100 批量的端到端编排与报告
│   ├── recipe.py             # 复盘食谱：真实交餐 -> 履历、补绑定原料批、签署试课输入
│   ├── teaching.py           # 教学台：本班承诺/讲师范围/试做名额 -> 合成食谱/试做/发课件
│   ├── teaching_scenarios.py # 教学厨房端到端编排、两条路线与反事实报告
│   ├── reporting.py          # JSON / Markdown 报告渲染
│   └── cli.py                # 命令行：demo / convert / batch / acceptance / lesson
├── tests/                    # 53 个 unittest 用例（规则、路线、情景、批量、教学、持久化）
├── data/
│   ├── old_vouchers_100.json # 100 旧券 + 4 捐款范围 + 50 确认 + 班次宴席餐位（确定性生成）
│   ├── acceptance_shift.json # 最终验收班次（新捐款/自定义宴席/唯一设备额度）
│   └── teaching_lesson.json  # 教学厨房：班级承诺/讲师许可/试做名额/原料批与替代绑定
├── scripts/build_fixtures.py # 重新生成 data/ 下两个夹具
├── output/                   # 运行产物：实录、总报告、验收报告、批量报告、各类台账 JSON
├── main.py                   # python3 main.py [demo|batch|acceptance|convert]
├── solution.py                # 顶层便捷 API（from solution import ConversionWindow, ...）
├── run_demo.sh / run_tests.sh
├── pyproject.toml / requirements.txt
└── README.md
```

---

## 4. 快速开始

```bash
# 1) 运行题面全流程（生成 output/ 下所有报告；内置 24 项核验全部 PASS，退出码 0）
python3 main.py demo
# 等价：bash run_demo.sh

# 2) 跑测试（53 个用例）
bash run_tests.sh
# 或：python3 -m unittest discover -s tests -t . -v
# 若安装了 pytest：pytest -q

# 3) 单独子命令
python3 -m meal_vouchers.cli convert     --input data/old_vouchers_100.json
python3 -m meal_vouchers.cli batch
python3 -m meal_vouchers.cli acceptance
python3 -m meal_vouchers.cli lesson      # 教学厨房：复盘食谱 -> 试课 -> 合成食谱/课件
```

每次 `demo` 会重写 `output/`：

- `demo_transcript.md`：中文办理实录（规则、三情形、两路线、验收班次、50 张清单、隐私/核验视图）；
- `demo_report.json`：结构化总报告与全部核验项；
- `acceptance_report.json`：验收班次每一步的评估、结果、领取/待补/换发记录与店台账；
- `batch_report.json`：50 张新券逐张的两条路线受理明细；
- `teaching_report.json` / `teaching_transcript.md`：教学厨房链路（真实交餐履历、试课输入记录、
  合成食谱、试做结果、课件按食段发放与停发、两条路线与名额查询）；
- `conversion_*.json` / `shop_*.json`：转换登记簿与公益店已领取簿（可 `ConversionWindow.load_ledger` 重载）。

---

## 5. 核心语义与设计决策

### 5.1 用途匹配是“分份级”而非“券面级”

每张新券由两个 `PortionLot` 组成，每份独立携带 `scope`：

- `scope="ELDER"`（受限）：只能交 `ELDER` 宴席；
- `scope="CHILDREN"` / `"DIABETIC"` / 任意自定义 code：只能交同名宴席；
- `scope="ALL"`（捐款批准面向所有会场）：可交店里任何已登记宴席。

整券能否在某宴席一次性签两份，等价于“**全部在效分份都允许该宴席且餐位够**”。
因此 `[ELDER, ALL]` 的整券共同适用宴席是 `{ELDER}`（通用份不收窄受限份）；
`[CHILDREN, ELDER]` 的共同适用集合为空——这正是验收混合券必须换发的原因。

### 5.2 两条办理路线（题面“选一种完成”）

- **路线一（选定为主线）：分份来源保留。** 转换时不丢弃任何来源；有拆分能力的柜台
  可按 `lot_id` 把不同分份交到不同宴席（`settle_lot`）。若现场设备只认整张新券
  （旧式整刷机），先经可拆券设备 `reissue_split` 把母券换成每份一张的 `split_child`
  （新号 `母券号-S1/S2`），母券置 `reissued`，子券与母券**共享同一批 `PortionLot`/`lot_id`**，
  所以换发不会产生新的可重复花用额度。
- **路线二（对照实现）：签整券。** 当两份存在共同适用宴席且餐位足够时，
  `settle_whole` 一次写两条领取记录、扣两份餐位，走旧式整刷机。
  若之后两桌需求拆开（`run_route_whole_demo` 2b），回到留存的分份记录执行换发，
  再把子券分别交到老人桌与儿童桌（通用份依批准可去儿童宴）。

### 5.3 资源约束的建模

- **餐位**：`CharityShop.seats_remaining[banquet]`，交餐原子校验、扣减、绝不为负；
  桌单按整单原子处理——相容份数或餐位不足时登记 `PendingRecord`，不做“发一半”的歧义扣减
  （题面明确“原两份整单待补”）。
- **可拆券设备**：`SplitDevice(reissue_capacity=N)` 表示该班次换发作业额度。
  验收配置按题面“仅一台可拆券设备的班次”设 `SPLIT-01` 容量 1：第一张混合券用掉唯一额度后，
  第二张混合券换发抛 `DeviceCapacityError`，编排层据此把两桌登记待补。
  把配置改成 `reissue_capacity: 2` 后，测试 `test_extra_device_capacity_second_mixed_voucher_can_reissue`
  验证第二张也能换发交餐（6 份全部真实交餐、0 待补）——说明该约束是输入参数而非硬编码。

### 5.4 防重与隐私

- 转换侧：旧号集合 `used_old_nos`、确认 ID 去重、转换登记簿落盘；跨进程重载后旧号仍不可再换（有测试）。
- 兑付侧：`_claimed_lot_ids` + `lot.consumed` 双重去重；母券/子券共享 lot_id，
  任何一张凭证重复兑付都会被 `AlreadyClaimedError` 拦截。
- 视图隔离：领券人凭条只含凭证号、份数、各份**用途标签**与适用宴席；
  店员 `clerk_view` 才含来源旧号、捐款编号、批准范围、转换记录。
  有测试断言领券人 JSON 中不出现 `OLD-*` / `D-*` / “捐款编号”。

### 5.5 确定性与可复算

夹具由 `scripts/build_fixtures.py` 按显式配对类型表生成（固定时钟 `2026-12-02T12:00:00+08:00+08:00`），
批量受理按新券号顺序、分配选择“试算剩余餐位最多、并列按 code 字典序”，
两次运行结果逐张一致（`test_batch_is_deterministic_across_runs`）。

---

## 6. 输入 JSON 契约（接受新捐款编号与自定义宴席）

`old_vouchers_100.json` 既是样例也是 schema 示范：

```json
{
  "meta": {"clock": "2026-12-02T12:00:00+08:00"},
  "banquets": [
    {"code": "ELDER", "name": "老人餐", "seats": 30, "custom": false},
    {"code": "CHILDREN", "name": "儿童餐", "seats": 14, "custom": true}
  ],
  "donations": [
    {"donation_id": "D-ELDER", "name": "敬老餐专项捐助", "scope": "ELDER"},
    {"donation_id": "D-ALL", "name": "社区通用餐捐助", "scope": "ALL"},
    {"donation_id": "D-CHILD-2026", "name": "新捐款", "scope": "CHILDREN"}
  ],
  "old_vouchers": [
    {"old_no": "OLD-0001", "holder_id": "H01", "donation_id": "D-ELDER", "meal_portions": 1}
  ],
  "exchange_confirmations": [
    {"confirmation_id": "CF-001", "old_nos": ["OLD-0001", "OLD-0002"],
     "holder_id": "H01", "confirmed_at": "2026-12-02T12:00:00+08:00"}
  ]
}
```

- `donations[].scope` 为 `"ALL"`（面向所有会场）或任意宴席 `code`（受限用途）；
  新捐款编号、新宴席 code 直接出现即可，系统不做白名单限制。
- `acceptance_shift.json` 额外包含 `devices`（可拆券设备及班次换发额度）与 `steps`
  （`whole_order` / `mixed_reissue` 两类办理步骤及桌单需求）。

Python API 最小示例：

```python
from meal_vouchers import ConversionWindow, CharityShop, SplitDevice, TableOrder, ShiftRunner

win = ConversionWindow(new_no_prefix="NV")
win.register_donation_dict({"donation_id": "D1", "scope": "ELDER"})
win.register_donation_dict({"donation_id": "D2", "scope": "ALL"})
win.register_old_voucher_dict({"old_no": "O1", "holder_id": "H", "donation_id": "D1"})
win.register_old_voucher_dict({"old_no": "O2", "holder_id": "H", "donation_id": "D2"})
nv = win.convert(ExchangeConfirmation("C1", ("O1", "O2"), "H"))  # -> NV-0001

shop = CharityShop()
shop.register_banquet("ELDER", "老人餐", 2)
shop.register_credential(nv)
result = ShiftRunner(shop).run_order(TableOrder("T1", "ELDER", 2, nv.new_no))
print(result.disposition, len(result.claims))   # 真实交餐 2
print(win.holder_receipt(nv.new_no))            # 领券人视图（无来源）
print(win.clerk_trace(nv.new_no))               # 店员来源核验
```

---

## 7. 测试覆盖

`python3 -m unittest discover -s tests -t .`（53 用例，全部通过）：

- `tests/test_conversion.py`（12）：配对规则、跨持有人拒绝、旧号/确认防重、未知捐款、
  配对份数、自动配对与单数剩余、双视图隐私、新捐款/自定义宴席、登记簿重载防重；
- `tests/test_shop_routes.py`（12）：整券交餐、用途不符/餐位不足不扣账、重复领取拦截、
  餐位跨单不可复用、分份跨两宴、受限份不可串宴、设备额度 1/2、母券重复换发拒绝、
  **来次无关性回归**（通用份在前/在后都分别交餐）；
- `tests/test_scenarios.py`（6）：三情形与路线二编排全核验、验收班次默认/文件配置/
  设备扩容、`run_demo` 端到端产物与关键词；
- `tests/test_batch.py`（4）：100/50 夹具形状、锁定结果（35/33、70/66、来源唯一）、确定性、产物落盘；
- `tests/test_teaching.py`（19）：履历只取真实交餐、补绑定替代料、签署/篡改检测、
  合格食谱全发、替代料试做可/课件停、缩减许可不发、名额真实耗用、端到端报告与产物。

---

## 8. 备注与边界

- 本实现是**业务内核 + CLI/JSON 接口 + 可执行情景实录**，未引入 Web 框架；
  `ConversionWindow`/`CharityShop` 均为普通 Python 对象，可直接包一层 HTTP/RPC。
- 时间默认取当前时间；所有演示/测试通过 `clock` 注入固定时钟，保证报告可复现。
- `output/` 中 JSON 台账是演示运行产物；删除后运行 `demo` 会按 `data/` 夹具重建。
- 若要调整标题问题的答案，改 `scripts/build_fixtures.py` 中的持有人配对表或
  `data/...` 中的餐位，重新 `bash run_demo.sh` 即可；`tests/test_batch.py` 中锁定的
  35/33 等数字需按新结果同步。

---

## 9. 教学厨房：真实交餐复盘食谱 -> 试课输入 -> 合成食谱/试做/课件

题目把“社区餐做复盘食谱、再给示范课做试课输入”的链路映射到同一套餐券内核上：

| 教学厨房概念 | 对应实现 |
| --- | --- |
| 餐券名册里的配方（只代表承诺） | `NewVoucher` / `holder_view`；候补桌未必领到餐 |
| 真实交餐 | 公益店 `CharityShop.claims`（`ClaimRecord`） |
| 原料批 / 替代成分 | `recipe.IngredientBatch`（`supersedes` 指向被替代原批） |
| 菜谱履历（只来自真实交餐） | `recipe.build_recipe_history`：逐条 `ClaimRecord` -> `PortionUse` |
| 餐端补绑定 | 按**来源旧号**绑定实际原料批；换发子券与母券共享旧号，故换发链仍可归账 |
| 可作试课输入的记录 | `recipe.sign_trial_class_input`（按真实交餐份次签署，SHA-256 摘要可校验） |
| 本班承诺 / 讲师配方范围 / 独立试做名额 | `teaching.ClassCommitment` / `InstructorLicense` / `TeachingDesk` 名额 |
| 第二天可发的合成食谱与可查试做结果 | `TeachingDesk.make_synthetic_recipe` -> `SyntheticRecipe` / `TrialResult` |
| 课件按食段发放 | `TeachingDesk.issue_lectureware / lectureware_query`（发放点=实际课入口） |

核心裁决规则：

- **试做**：记录真实有效、三方食段有交集、本班名额未用尽即可试做；未复核的替代料
  **可以试做**（试做即评估），试做成功**真实耗用**本班一个名额（`used == 试做条数`）。
- **发课件**：逐食段需同时满足“在班级承诺内、实际原料批已复核、授课人课件许可覆盖”，
  否则停发并给出原因码（`BATCH_UNREVIEWED` / `LICENSE_RESTRICTED` / `NOT_IN_COMMITMENT`）。
- **反事实**（`data/teaching_lesson.json`，`cli lesson` 与 `demo` 均演练）：
  1. **合格食谱**：全批已复核 -> 试做成功、全部课件可发；
  2. **换用另一批替代料（教师权限固定）**：未复核替代料仍可试做，但老人软食/儿童营养餐
     课件停发，只有通用杂粮饭课件可发——**试做与发课件结果不同**；
  3. **合格履历、只缩减授课人许可**：食谱仍合格，被缩减的儿童营养餐课件现场查为“未发”；
  4. **甲班旧承诺 vs 邻里班新版**：甲班旧菜谱承诺已发须始终兑现；开课前只够复核一次
     （`B-ELDER-SUB-01`），儿童营养餐替代料 `B-CHILD-SUB-01` 有可核记录但未复核。
     - 路线一（**未选，整份复做新增许可**）：只要还有未复核食段就不能新增整份许可；
     - **路线二（选定，按真实独立食段局部放行）**：已复核的老人软食、通用杂粮饭新版课件
       在实际课入口可领，儿童营养餐**停到复核完成**，余下以甲班原可教内容履约；
       复核 `B-CHILD-SUB-01` 后儿童营养餐即恢复可领（有条件停发）。
     - 两条路线的新版覆盖不同，但都兑现甲班原有承诺；真实耗用名额按班级可查
       （`quota_query`，含 `quota / used / remaining / results`）。

真实交餐来源是验收班次的已领取簿：4 份真实交餐（`OLD-A1/A2/B2/B1`）进入履历；
候补的 `ACC-3`（`OLD-C1/C2`）只是名册承诺，从未领到餐，**不入任何履历**。这一区分
由 `test_history_is_real_serving_only` 锁定。

Python API 最小示例：

```python
from meal_vouchers import (BatchRegistry, IngredientBatch, build_recipe_history,
                           sign_trial_class_input, TeachingDesk, ClassCommitment,
                           InstructorLicense)

reg = BatchRegistry().register(IngredientBatch("B1", "ELDER", "verified"))
hist = build_recipe_history(shop.claims, reg, "PROD-1",
                            component_by_old={"OLD-A1": "ELDER"},
                            binding={"OLD-A1": "B1"})
rec = sign_trial_class_input(hist, "CLASS-1")           # 按真实交餐份次签署

desk = TeachingDesk()
desk.register_class(ClassCommitment("CLASS-1", committed_segments=["ELDER"]))
desk.register_instructor(InstructorLicense("I1", ["ELDER"], ["ELDER"]))
desk.set_trial_quota("CLASS-1", 2)
recipe = desk.make_synthetic_recipe(rec, "CLASS-1", "I1")  # 试做并耗用 1 名额
for d in desk.issue_lectureware(recipe.recipe_id):
    print(d["segment"], d["issued"], d["hold_reason"])
```
