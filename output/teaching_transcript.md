# 教学厨房 · 真实交餐复盘食谱与示范课发放实录

生成时钟（脚本固定）：2026-12-02T18:00:00+08:00

## 一、真实交餐 -> 菜谱履历（承诺不入账，换发链补绑定）

来源为验收班次公益店已领取簿的真实交餐 4 份；候补的 OLD-C1, OLD-C2 只是餐券名册里的承诺，候补桌从未领到餐，因此不进入任何菜谱履历。

每条真实交餐按来源旧号补绑定到当次实际使用原料批与被替代成分；换发子券（如 NV-ACC-0002-S1/S2）与母券共享来源旧号，所以换发链上的有效兑付仍能正确归入履历。

真实交餐（补绑定实际原料批）

| 领取记录 | 凭证 | 宴席 | 来源旧号 | 食段 | 实际原料批 | 替代原批 |
| --- | --- | --- | --- | --- | --- | --- |
| NV-ACC-0001#P1 | NV-ACC-0001 | ELDER | OLD-A1 | 老人软食 | B-ELDER-01 | — |
| NV-ACC-0001#P2 | NV-ACC-0001 | ELDER | OLD-A2 | 通用杂粮饭 | B-SIDE-01 | — |
| NV-ACC-0002#P2 | NV-ACC-0002-S2 | ELDER | OLD-B2 | 老人软食 | B-ELDER-01 | — |
| NV-ACC-0002#P1 | NV-ACC-0002-S1 | CHILDREN | OLD-B1 | 儿童营养餐 | B-CHILD-01 | — |

## 二、合格食谱：试做成功、全食段课件可发

试课输入记录 TCI-PROD-ACC-DEMO-CLASS-LIN 按真实交餐 4 份次签署，摘要 d6b5d68c62906e71… 可供校验。

教学台按邻里班承诺、授课人配方范围与独立试做名额试做，生成合成食谱 SYN-0001（qualified=True），三食段课件均在实际课入口发放。

**合成食谱（合格履历）**

```json
{
  "recipe_id": "SYN-0001",
  "class_id": "CLASS-LIN",
  "instructor_id": "INSTR-A",
  "source_record_id": "TCI-PROD-ACC-DEMO-CLASS-LIN",
  "production_id": "PROD-ACC-DEMO",
  "segments": [
    "CHILD_NUTRITION",
    "ELDER_MAIN",
    "GENERAL_SIDE"
  ],
  "portion_count": 4,
  "actual_batches": [
    "B-CHILD-01",
    "B-ELDER-01",
    "B-SIDE-01"
  ],
  "qualified": true,
  "trial_id": "TRY-0001",
  "at": "2026-12-02T18:00:00+08:00",
  "uses": [
    {
      "lot_id": "NV-ACC-0001#P1",
      "order_id": "T-ACC-E1",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0001",
      "source_old_no": "OLD-A1",
      "donation_id": "D-ELDER",
      "scope": "ELDER",
      "component": "ELDER_MAIN",
      "actual_batch_id": "B-ELDER-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0001#P2",
      "order_id": "T-ACC-E1",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0001",
      "source_old_no": "OLD-A2",
      "donation_id": "D-ALL",
      "scope": "ALL",
      "component": "GENERAL_SIDE",
      "actual_batch_id": "B-SIDE-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0002#P2",
      "order_id": "T-ACC-E2",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0002-S2",
      "source_old_no": "OLD-B2",
      "donation_id": "D-ELDER",
      "scope": "ELDER",
      "component": "ELDER_MAIN",
      "actual_batch_id": "B-ELDER-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0002#P1",
      "order_id": "T-ACC-C1",
      "banquet_code": "CHILDREN",
      "credential_no": "NV-ACC-0002-S1",
      "source_old_no": "OLD-B1",
      "donation_id": "D-CHILD-2026",
      "scope": "CHILDREN",
      "component": "CHILD_NUTRITION",
      "actual_batch_id": "B-CHILD-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    }
  ]
}
```

## 三、换用另一批替代料（授课人权限固定）：试做可、课件停到复核

把履历换成使用未复核替代料（老人软食 B-ELDER-SUB-01、儿童营养餐 B-CHILD-SUB-01），授课人权限保持不变。试做本身是对原料的评估，因此照常成功；但受影响食段的课件停到复核完成，只有通用杂粮饭课件仍可发。

**替代料合成食谱**

```json
{
  "recipe_id": "SYN-0002",
  "class_id": "CLASS-LIN",
  "instructor_id": "INSTR-A",
  "source_record_id": "TCI-PROD-ACC-DEMO-CLASS-LIN",
  "production_id": "PROD-ACC-DEMO",
  "segments": [
    "CHILD_NUTRITION",
    "ELDER_MAIN",
    "GENERAL_SIDE"
  ],
  "portion_count": 4,
  "actual_batches": [
    "B-CHILD-SUB-01",
    "B-ELDER-SUB-01",
    "B-SIDE-01"
  ],
  "qualified": false,
  "trial_id": "TRY-0002",
  "at": "2026-12-02T18:00:00+08:00",
  "uses": [
    {
      "lot_id": "NV-ACC-0001#P1",
      "order_id": "T-ACC-E1",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0001",
      "source_old_no": "OLD-A1",
      "donation_id": "D-ELDER",
      "scope": "ELDER",
      "component": "ELDER_MAIN",
      "actual_batch_id": "B-ELDER-SUB-01",
      "substituted_for": "B-ELDER-01",
      "review_state": "unreviewed",
      "review_label": "未复核"
    },
    {
      "lot_id": "NV-ACC-0001#P2",
      "order_id": "T-ACC-E1",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0001",
      "source_old_no": "OLD-A2",
      "donation_id": "D-ALL",
      "scope": "ALL",
      "component": "GENERAL_SIDE",
      "actual_batch_id": "B-SIDE-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0002#P2",
      "order_id": "T-ACC-E2",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0002-S2",
      "source_old_no": "OLD-B2",
      "donation_id": "D-ELDER",
      "scope": "ELDER",
      "component": "ELDER_MAIN",
      "actual_batch_id": "B-ELDER-SUB-01",
      "substituted_for": "B-ELDER-01",
      "review_state": "unreviewed",
      "review_label": "未复核"
    },
    {
      "lot_id": "NV-ACC-0002#P1",
      "order_id": "T-ACC-C1",
      "banquet_code": "CHILDREN",
      "credential_no": "NV-ACC-0002-S1",
      "source_old_no": "OLD-B1",
      "donation_id": "D-CHILD-2026",
      "scope": "CHILDREN",
      "component": "CHILD_NUTRITION",
      "actual_batch_id": "B-CHILD-SUB-01",
      "substituted_for": "B-CHILD-01",
      "review_state": "unreviewed",
      "review_label": "未复核"
    }
  ]
}
```

## 四、合格履历 + 只缩减授课人许可：现场查课件是否已发

沿用合格履历，仅把授课人课件许可收窄到不含儿童营养餐。食谱本身仍合格，但儿童营养餐课件在现场发放口查为“未发”。

**缩减许可后的合成食谱**

```json
{
  "recipe_id": "SYN-0003",
  "class_id": "CLASS-LIN",
  "instructor_id": "INSTR-A",
  "source_record_id": "TCI-PROD-ACC-DEMO-CLASS-LIN",
  "production_id": "PROD-ACC-DEMO",
  "segments": [
    "CHILD_NUTRITION",
    "ELDER_MAIN",
    "GENERAL_SIDE"
  ],
  "portion_count": 4,
  "actual_batches": [
    "B-CHILD-01",
    "B-ELDER-01",
    "B-SIDE-01"
  ],
  "qualified": true,
  "trial_id": "TRY-0003",
  "at": "2026-12-02T18:00:00+08:00",
  "uses": [
    {
      "lot_id": "NV-ACC-0001#P1",
      "order_id": "T-ACC-E1",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0001",
      "source_old_no": "OLD-A1",
      "donation_id": "D-ELDER",
      "scope": "ELDER",
      "component": "ELDER_MAIN",
      "actual_batch_id": "B-ELDER-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0001#P2",
      "order_id": "T-ACC-E1",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0001",
      "source_old_no": "OLD-A2",
      "donation_id": "D-ALL",
      "scope": "ALL",
      "component": "GENERAL_SIDE",
      "actual_batch_id": "B-SIDE-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0002#P2",
      "order_id": "T-ACC-E2",
      "banquet_code": "ELDER",
      "credential_no": "NV-ACC-0002-S2",
      "source_old_no": "OLD-B2",
      "donation_id": "D-ELDER",
      "scope": "ELDER",
      "component": "ELDER_MAIN",
      "actual_batch_id": "B-ELDER-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    },
    {
      "lot_id": "NV-ACC-0002#P1",
      "order_id": "T-ACC-C1",
      "banquet_code": "CHILDREN",
      "credential_no": "NV-ACC-0002-S1",
      "source_old_no": "OLD-B1",
      "donation_id": "D-CHILD-2026",
      "scope": "CHILDREN",
      "component": "CHILD_NUTRITION",
      "actual_batch_id": "B-CHILD-01",
      "substituted_for": null,
      "review_state": "verified",
      "review_label": "已复核"
    }
  ]
}
```

**实际课入口发放查询**

```json
{
  "recipe_id": "SYN-0004",
  "class_id": "CLASS-LIN",
  "qualified": false,
  "point": "实际课入口",
  "segments": [
    {
      "segment": "CHILD_NUTRITION",
      "issued": false,
      "hold_reason": "BATCH_UNREVIEWED",
      "hold_text": "实际原料批未复核，停到复核完成",
      "actual_batches": [
        "B-CHILD-SUB-01"
      ],
      "unreviewed_batches": [
        "B-CHILD-SUB-01"
      ],
      "picked_up": false
    },
    {
      "segment": "ELDER_MAIN",
      "issued": true,
      "hold_reason": null,
      "hold_text": "",
      "actual_batches": [
        "B-ELDER-SUB-01"
      ],
      "unreviewed_batches": [],
      "picked_up": true
    },
    {
      "segment": "GENERAL_SIDE",
      "issued": true,
      "hold_reason": null,
      "hold_text": "",
      "actual_batches": [
        "B-SIDE-01"
      ],
      "unreviewed_batches": [],
      "picked_up": true
    }
  ],
  "issued_segments": [
    "ELDER_MAIN",
    "GENERAL_SIDE"
  ],
  "held_segments": [
    "CHILD_NUTRITION"
  ]
}
```

## 五、甲班旧承诺 vs 邻里班新版：选定路线与停发/可领清单

甲班的旧菜谱使用承诺已发（四食段均已交付）；邻里班接受当天实做的新版。

开课前只够复核一次（已复核 B-ELDER-SUB-01）；儿童营养餐的替代料 B-CHILD-SUB-01 虽有可核记录，开课时仍未复核。

选定：路线二：依据真实独立食段对局部新读者放行，余下用原可教内容履约。已复核的老人软食、通用杂粮饭新版课件可在实际课入口领取；儿童营养餐停到复核完成，余下以甲班原可教内容履约。两条路线的新版覆盖不同，但都兑现甲班原有承诺。

复核完成后补做复核 B-CHILD-SUB-01，儿童营养餐课件随即恢复可领（儿童营养餐、老人软食、通用杂粮饭），可见“停到复核完成”是有条件停发。

两条路线对比（甲班原有承诺均兑现）

| 路线 | 能否新增整份许可 | 停止到复核完成的食段 | 实际课入口可领 |
| --- | --- | --- | --- |
| 整份复做 | 否（有未复核） | 儿童营养餐 | （整份不放行） |
| 按独立食段（选定） | — | 儿童营养餐 | 老人软食、通用杂粮饭 |

真实耗用的试做名额（按班级可查）

| 班级 | 名额 | 真实耗用 | 剩余 |
| --- | --- | --- | --- |
| CLASS-LIN | 6 | 5 | 1 |
| CLASS-JIA | 2 | 0 | 2 |

## 附：自动核验

- [PASS] 菜谱履历仅来自真实交餐，候补承诺不入账
- [PASS] 换发链补绑定：换发子券的真实交餐仍正确归到来源旧号
- [PASS] 合格食谱：全食段课件已发
- [PASS] 换用替代料（权限固定）：试做成功但未复核食段课件停发
- [PASS] 合格履历 + 缩减授课许可：被缩减食段课件现场查为未发
- [PASS] 路线一（整份复做，未选）：有未复核食段 -> 不新增整份许可，甲班旧承诺仍兑现
- [PASS] 路线二（选定，按独立食段）：已复核食段新读者可领，未复核食段停到复核
- [PASS] 复核完成后：儿童营养餐课件恢复可领（有条件停发）
