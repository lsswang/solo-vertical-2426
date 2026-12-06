"""教学厨房情景编排：从**真实交餐**派生菜谱履历，签署试课输入记录，
再由教学台按“班级承诺 + 讲师配方范围 + 独立试做名额”生成第二天可发的
合成食谱与可查试做结果，并裁决课件（讲义）在“实际课入口”的发放。

覆盖题目要求的四个反事实：

1. 合格食谱：全部实际原料批已复核 -> 试做成功、全部食段课件可发。
2. 换用替代料（授课人权限固定）：未复核的替代料**可试做**（试做即评估），
   但该食段课件**停到复核完成**——试做与发课件结果不同。
3. 合格履历、只缩减授课人许可：即便食谱合格，被缩减的食段课件也不发；
   现场查“是否已发”只显示仍在许可内的食段。
4. 甲班旧承诺 vs 邻里班新版的两条路线：整份复做新增许可 / 按真实独立食段
   局部放行；选一路，写明停到的食段、实际课入口已可领的课件、真实耗用名额查询。
"""

from __future__ import annotations

import os
from typing import Any

from .recipe import (
    BatchRegistry,
    RecipeHistory,
    VERIFIED,
    build_recipe_history,
    sign_trial_class_input,
)
from .reporting import write_json
from .scenarios import (
    CLOCK,
    DATA_DIR,
    OUTPUT_DIR,
    load_acceptance_config,
    run_acceptance_shift,
)
from .teaching import (
    ClassCommitment,
    InstructorLicense,
    TeachingDesk,
    HOLD_BATCH_UNREVIEWED,
    HOLD_LICENSE_RESTRICTED,
)

COMPONENT_NAMES = {
    "ELDER_MAIN": "老人软食",
    "GENERAL_SIDE": "通用杂粮饭",
    "CHILD_NUTRITION": "儿童营养餐",
}

DEFAULT_TEACHING_LESSON: dict[str, Any] = {
    "clock": "2026-12-02T18:00:00+08:00",
    "production": {
        "source": "acceptance_shift",
        "production_id": "PROD-ACC-DEMO",
        "note": "只取验收班次里真实交餐的 4 份；候补的 ACC-3 承诺不入履历",
    },
    "component_by_old": {
        "OLD-A1": "ELDER_MAIN",
        "OLD-A2": "GENERAL_SIDE",
        "OLD-B2": "ELDER_MAIN",
        "OLD-B1": "CHILD_NUTRITION",
    },
    "batches": [
        {"batch_id": "B-ELDER-01", "component": "ELDER_MAIN",
         "review_state": "verified", "note": "已复核原批"},
        {"batch_id": "B-SIDE-01", "component": "GENERAL_SIDE",
         "review_state": "verified", "note": "已复核原批"},
        {"batch_id": "B-CHILD-01", "component": "CHILD_NUTRITION",
         "review_state": "verified", "note": "已复核原批"},
        {"batch_id": "B-ELDER-SUB-01", "component": "ELDER_MAIN",
         "review_state": "unreviewed", "supersedes": "B-ELDER-01",
         "note": "老人软食的替代料（开课前可复核一次）"},
        {"batch_id": "B-CHILD-SUB-01", "component": "CHILD_NUTRITION",
         "review_state": "unreviewed", "supersedes": "B-CHILD-01",
         "note": "儿童营养餐的替代料（开课前尚未复核，但有可核记录）"},
    ],
    "qualified_binding": {
        "OLD-A1": "B-ELDER-01",
        "OLD-A2": "B-SIDE-01",
        "OLD-B2": "B-ELDER-01",
        "OLD-B1": "B-CHILD-01",
    },
    "substitute_binding": {
        "OLD-A1": "B-ELDER-SUB-01",
        "OLD-A2": "B-SIDE-01",
        "OLD-B2": "B-ELDER-SUB-01",
        "OLD-B1": "B-CHILD-SUB-01",
    },
    "legacy_class": "CLASS-JIA",
    "new_class": "CLASS-LIN",
    "lead_instructor": "INSTR-A",
    "classes": [
        {"class_id": "CLASS-JIA", "name": "甲班",
         "committed_segments": ["ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"],
         "delivered_segments": ["ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"],
         "issued_lectureware": ["甲班旧版食谱"],
         "note": "旧菜谱使用承诺已发（四食段），须始终兑现"},
        {"class_id": "CLASS-LIN", "name": "邻里班",
         "committed_segments": ["ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"],
         "delivered_segments": [],
         "issued_lectureware": [],
         "note": "接受当天实做的新版"},
    ],
    "instructors": [
        {"instructor_id": "INSTR-A", "name": "授课人 A",
         "allowed_segments": ["ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"],
         "lectureware_segments": ["ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"],
         "note": "配方使用范围与课件发放范围初始为全部三食段"},
    ],
    "trial_quota": {"CLASS-LIN": 6, "CLASS-JIA": 2},
    "pre_class_review": ["B-ELDER-SUB-01"],
    "reviewable_later": ["B-CHILD-SUB-01"],
}


def load_teaching_lesson(path: str | None = None) -> dict[str, Any]:
    path = path or os.path.join(DATA_DIR, "teaching_lesson.json")
    if path and os.path.exists(path):
        import json
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_TEACHING_LESSON


def _registry(cfg: dict[str, Any]) -> BatchRegistry:
    reg = BatchRegistry()
    for b in cfg["batches"]:
        reg.register_dict(b)
    return reg


def _history(shop, cfg: dict[str, Any], registry: BatchRegistry,
             binding_key: str, production_id: str) -> RecipeHistory:
    return build_recipe_history(
        shop.claims, registry, production_id=production_id,
        component_by_old=cfg["component_by_old"],
        binding=cfg[binding_key], clock=cfg.get("clock", CLOCK))


def _desk(cfg: dict[str, Any]) -> TeachingDesk:
    desk = TeachingDesk(clock=cfg.get("clock", CLOCK))
    for c in cfg["classes"]:
        desk.register_class(ClassCommitment(
            class_id=c["class_id"], name=c.get("name", ""),
            committed_segments=list(c.get("committed_segments", [])),
            delivered_segments=list(c.get("delivered_segments", [])),
            issued_lectureware=list(c.get("issued_lectureware", [])),
            note=c.get("note", "")))
    for i in cfg["instructors"]:
        desk.register_instructor(InstructorLicense(
            instructor_id=i["instructor_id"],
            allowed_segments=list(i.get("allowed_segments", [])),
            lectureware_segments=list(i.get("lectureware_segments", [])),
            note=i.get("note", "")))
    for cid, q in cfg.get("trial_quota", {}).items():
        desk.set_trial_quota(cid, int(q))
    return desk


def _name(code: str) -> str:
    return COMPONENT_NAMES.get(code, code)


def run_teaching_lesson(config: dict[str, Any] | None = None,
                        out_dir: str = OUTPUT_DIR,
                        shop=None) -> dict[str, Any]:
    cfg = config or load_teaching_lesson()
    clock = cfg.get("clock", CLOCK)
    production_id = cfg["production"]["production_id"]
    new_class = cfg["new_class"]
    legacy_class = cfg["legacy_class"]
    instructor = cfg["lead_instructor"]

    # 1) 真实交餐来源：验收班次的公益店已领取簿（只含真实交出的 4 份）
    if shop is None:
        shop = run_acceptance_shift(load_acceptance_config(), out_dir,
                                    keep_shop=True)
    real_claims = list(shop.claims)

    checks: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []

    # 2) 合格履历（全部原批已复核）+ 试课输入记录
    reg_q = _registry(cfg)
    hist_q = _history(shop, cfg, reg_q, "qualified_binding", production_id)
    rec_q = sign_trial_class_input(hist_q, class_id=new_class,
                                   signed_by="SHOP-CLERK", clock=clock)

    # 履历只来自真实交餐，候补承诺不进账
    claimed_old = {c.source_old_no for c in real_claims}
    hist_old = {u.source_old_no for u in hist_q.uses}
    promise_old = {"OLD-C1", "OLD-C2"}  # ACC-3 只登记承诺，从未真实交餐
    checks.append({
        "name": "菜谱履历仅来自真实交餐，候补承诺不入账",
        "ok": hist_q.portion_count() == len(real_claims)
              and hist_old == claimed_old
              and not (hist_old & promise_old),
        "detail": {"real_claims": len(real_claims),
                   "history_portions": hist_q.portion_count(),
                   "history_old_nos": sorted(hist_old),
                   "excluded_promises": sorted(promise_old),
                   "claims": [c.claim_id for c in real_claims]},
    })
    # 换发链上的有效兑付仍能按来源旧号补绑定
    reissued_cred = {c.credential_no for c in real_claims if "-S" in c.credential_no}
    checks.append({
        "name": "换发链补绑定：换发子券的真实交餐仍正确归到来源旧号",
        "ok": len(reissued_cred) >= 1
              and {"OLD-B1", "OLD-B2"} <= hist_old,
        "detail": {"reissued_credentials": sorted(reissued_cred),
                   "bound_old_nos": sorted(hist_old)},
    })

    desk = _desk(cfg)

    # ---- 合格食谱：全批已复核 -> 试做成功、全部课件可发
    rq = desk.make_synthetic_recipe(rec_q, new_class, instructor)
    dq = desk.issue_lectureware(rq.recipe_id, point="实际课入口")
    checks.append({
        "name": "合格食谱：全食段课件已发",
        "ok": rq.qualified and all(d["issued"] for d in dq),
        "detail": {"recipe": rq.to_dict(), "decisions": dq},
    })

    # ---- 换用另一批替代料（授课人权限固定）：试做可、课件停到复核
    reg_s = _registry(cfg)
    hist_s = _history(shop, cfg, reg_s, "substitute_binding", production_id)
    rec_s = sign_trial_class_input(hist_s, class_id=new_class,
                                   signed_by="SHOP-CLERK", clock=clock)
    trial_before = desk.trial_used(new_class)
    rs = desk.make_synthetic_recipe(rec_s, new_class, instructor)
    ds = desk.issue_lectureware(rs.recipe_id, point="实际课入口")
    held = {d["segment"] for d in ds if not d["issued"]}
    issued = {d["segment"] for d in ds if d["issued"]}
    checks.append({
        "name": "换用替代料（权限固定）：试做成功但未复核食段课件停发",
        "ok": not rs.qualified
              and desk.trial_used(new_class) == trial_before + 1
              and held == {"ELDER_MAIN", "CHILD_NUTRITION"}
              and issued == {"GENERAL_SIDE"}
              and all(d["hold_reason"] == HOLD_BATCH_UNREVIEWED
                      for d in ds if not d["issued"]),
        "detail": {"recipe": rs.to_dict(), "trial_report": desk.trial_report(new_class),
                   "decisions": ds},
    })

    # ---- 合格履历、只缩减授课人许可：现场查课件是否已发
    inst = desk.instructors[instructor]
    full_license = list(inst.lectureware_segments)
    inst.lectureware_segments = [s for s in full_license if s != "CHILD_NUTRITION"]
    rr = desk.make_synthetic_recipe(rec_q, new_class, instructor)
    dr = desk.issue_lectureware(rr.recipe_id, point="实际课入口")
    query = desk.lectureware_query(rr.recipe_id, point="实际课入口")
    checks.append({
        "name": "合格履历 + 缩减授课许可：被缩减食段课件现场查为未发",
        "ok": rr.qualified
              and "CHILD_NUTRITION" in query["held_segments"]
              and "CHILD_NUTRITION" not in query["issued_segments"]
              and all(d["hold_reason"] in (HOLD_LICENSE_RESTRICTED, HOLD_BATCH_UNREVIEWED)
                      for d in dr if not d["issued"]),
        "detail": {"recipe": rr.to_dict(), "query": query},
    })
    inst.lectureware_segments = full_license  # 复原许可

    # ---- 甲班旧承诺 vs 邻里班新版：两条路线
    routes = _two_routes(cfg, shop, desk, production_id, clock)
    checks.extend(routes["checks"])

    # 真实耗用名额查询（按班级）
    quota_query = {
        cid: desk.trial_report(cid) for cid in cfg.get("trial_quota", {})
    }

    report = {
        "title": "教学厨房 · 真实交餐复盘食谱 -> 试课输入 -> 合成食谱/试做/课件",
        "clock": clock,
        "config": cfg,
        "component_names": COMPONENT_NAMES,
        "real_serving": {
            "source": cfg["production"]["source"],
            "claim_count": len(real_claims),
            "claims": [c.to_dict() for c in real_claims],
            "excluded_promises": sorted(promise_old),
        },
        "qualified_history": hist_q.to_dict(),
        "trial_class_input_record": rec_q.to_dict(),
        "substitute_history": hist_s.to_dict(),
        "checks": checks,
        "recipe_qualified": rq.to_dict(),
        "recipe_substitute": rs.to_dict(),
        "recipe_reduced_license": rr.to_dict(),
        "routes": routes["report"],
        "quota_query": quota_query,
        "desk": desk.to_dict(),
    }
    sections = _build_sections(report)
    report["sections"] = sections
    os.makedirs(out_dir, exist_ok=True)
    write_json(os.path.join(out_dir, "teaching_report.json"), report)
    with open(os.path.join(out_dir, "teaching_transcript.md"), "w",
              encoding="utf-8") as f:
        f.write(_render_transcript(report))
    return report


def _two_routes(cfg, shop, desk, production_id, clock) -> dict[str, Any]:
    """甲班旧承诺 + 邻里班新版：整份复做 / 按独立食段局部放行 两条路线。"""
    new_class = cfg["new_class"]
    legacy_class = cfg["legacy_class"]
    instructor = cfg["lead_instructor"]
    checks: list[dict[str, Any]] = []

    # 开课前只够复核一次：复核 B-ELDER-SUB；B-CHILD-SUB 仍是未复核（有可核记录）
    reg = _registry(cfg)
    for batch_id in cfg.get("pre_class_review", []):
        reg.set_review_state(batch_id, VERIFIED)
    hist = _history(shop, cfg, reg, "substitute_binding", production_id)
    rec = sign_trial_class_input(hist, class_id=new_class,
                                 signed_by="SHOP-CLERK", clock=clock)

    legacy = desk.classes[legacy_class]
    # 甲班原有承诺：旧食谱已发，覆盖其全部承诺食段（两路都不撤销）
    legacy_honored_before = set(legacy.committed_segments) <= set(legacy.delivered_segments)

    # ---- 路线一（未选，仅试算）：整份复做才能新增许可。
    # 整份复做要求全部食段的实际原料批都已复核；开课前只够复核一次，
    # 儿童营养餐替代料 B-CHILD-SUB-01 仍未复核 -> 不能新增整份许可。
    whole_unreviewed = sorted({
        u.component for u in hist.uses if u.review_state != VERIFIED})
    whole_can_add_license = not whole_unreviewed
    legacy_honored_whole = set(legacy.committed_segments) <= set(legacy.delivered_segments)
    checks.append({
        "name": "路线一（整份复做，未选）：有未复核食段 -> 不新增整份许可，甲班旧承诺仍兑现",
        "ok": (not whole_can_add_license) and legacy_honored_whole,
        "detail": {"halted_segments": whole_unreviewed,
                   "legacy_honored": legacy_honored_whole},
    })

    # ---- 路线二（选定）：按真实独立食段对局部新读者放行，余下用原可教内容履约。
    # 实际试做一次（真实耗用本班一个名额），并在实际课入口按食段发放。
    r_route = desk.make_synthetic_recipe(rec, new_class, instructor)
    decisions = desk.issue_lectureware(r_route.recipe_id, point="实际课入口")
    claimable = [d["segment"] for d in decisions if d["issued"]]
    halted = [d["segment"] for d in decisions if not d["issued"]]
    legacy_honored_seg = set(legacy.committed_segments) <= set(legacy.delivered_segments)
    checks.append({
        "name": "路线二（选定，按独立食段）：已复核食段新读者可领，未复核食段停到复核",
        "ok": set(claimable) == {"GENERAL_SIDE", "ELDER_MAIN"}
              and halted == ["CHILD_NUTRITION"]
              and legacy_honored_seg,
        "detail": {"recipe": r_route.to_dict(), "claimable": claimable,
                   "halted": halted, "decisions": decisions,
                   "legacy_honored": legacy_honored_seg},
    })

    check_query = desk.lectureware_query(r_route.recipe_id, point="实际课入口")

    # 复核后可放行：把 B-CHILD-SUB-01 补做复核，儿童营养餐即可在实际课入口领取，
    # 证明“停到复核完成”是有条件停发，而非永久停发。
    reg.set_review_state("B-CHILD-SUB-01", VERIFIED)
    hist_after = _history(shop, cfg, reg, "substitute_binding", production_id)
    rec_after = sign_trial_class_input(hist_after, class_id=new_class,
                                       signed_by="SHOP-CLERK", clock=clock)
    r_after = desk.make_synthetic_recipe(rec_after, new_class, instructor)
    desk.issue_lectureware(r_after.recipe_id, point="实际课入口")
    after_query = desk.lectureware_query(r_after.recipe_id, point="实际课入口")
    checks.append({
        "name": "复核完成后：儿童营养餐课件恢复可领（有条件停发）",
        "ok": r_after.qualified
              and set(after_query["issued_segments"])
                  == {"ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"},
        "detail": {"recipe": r_after.to_dict(), "query": after_query},
    })

    report = {
        "legacy_class": legacy_class,
        "new_class": new_class,
        "legacy_commitment": legacy.to_dict(),
        "legacy_honored": legacy_honored_before,
        "pre_class_review": cfg.get("pre_class_review", []),
        "reviewable_later": cfg.get("reviewable_later", []),
        "chosen_route": "per_segment",
        "chosen_route_label": "路线二：依据真实独立食段对局部新读者放行，余下用原可教内容履约",
        "route_whole": {
            "can_add_license": whole_can_add_license,
            "halted_segments": [_name(s) for s in whole_unreviewed],
            "legacy_honored": legacy_honored_whole,
            "note": "未选；整份复做需全食段复核通过才能新增许可",
        },
        "route_per_segment": {
            "recipe_id": r_route.recipe_id,
            "claimable_at_entrance": [_name(s) for s in claimable],
            "halted_until_review": [_name(s) for s in halted],
            "legacy_honored": legacy_honored_seg,
            "entrance_query": check_query,
        },
        "halted_until_review": [_name(s) for s in halted],
        "claimable_at_entrance": [_name(s) for s in claimable],
        "after_review": {
            "reviewed_batch": "B-CHILD-SUB-01",
            "recipe_id": r_after.recipe_id,
            "claimable_at_entrance": [_name(q)
                for q in after_query["issued_segments"]],
        },
        "quota_query": {cid: desk.trial_report(cid)
                        for cid in cfg.get("trial_quota", {})},
    }
    return {"checks": checks, "report": report}


def _build_sections(report: dict[str, Any]) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    rs = report["real_serving"]
    sections.append({
        "title": "一、真实交餐 -> 菜谱履历（承诺不入账，换发链补绑定）",
        "paragraphs": [
            f"来源为验收班次公益店已领取簿的真实交餐 {rs['claim_count']} 份；"
            f"候补的 {', '.join(rs['excluded_promises'])} 只是餐券名册里的承诺，"
            "候补桌从未领到餐，因此不进入任何菜谱履历。",
            "每条真实交餐按来源旧号补绑定到当次实际使用原料批与被替代成分；"
            "换发子券（如 NV-ACC-0002-S1/S2）与母券共享来源旧号，"
            "所以换发链上的有效兑付仍能正确归入履历。",
        ],
        "tables": [{
            "caption": "真实交餐（补绑定实际原料批）",
            "headers": ["领取记录", "凭证", "宴席", "来源旧号", "食段", "实际原料批", "替代原批"],
            "rows": [[u["lot_id"], u["credential_no"], u["banquet_code"],
                      u["source_old_no"], _name(u["component"]),
                      u["actual_batch_id"], u["substituted_for"] or "—"]
                     for u in report["qualified_history"]["uses"]],
        }],
    })

    q = report["recipe_qualified"]
    sections.append({
        "title": "二、合格食谱：试做成功、全食段课件可发",
        "paragraphs": [
            f"试课输入记录 {report['trial_class_input_record']['record_id']} 按真实交餐 "
            f"{report['trial_class_input_record']['portion_count']} 份次签署，摘要 "
            f"{report['trial_class_input_record']['digest'][:16]}… 可供校验。",
            f"教学台按邻里班承诺、授课人配方范围与独立试做名额试做，生成合成食谱 "
            f"{q['recipe_id']}（qualified={q['qualified']}），三食段课件均在实际课入口发放。",
        ],
        "blocks": [{"heading": "合成食谱（合格履历）", "data": q}],
    })

    sub = report["recipe_substitute"]
    sections.append({
        "title": "三、换用另一批替代料（授课人权限固定）：试做可、课件停到复核",
        "paragraphs": [
            "把履历换成使用未复核替代料（老人软食 B-ELDER-SUB-01、儿童营养餐 "
            "B-CHILD-SUB-01），授课人权限保持不变。试做本身是对原料的评估，因此照常成功；"
            "但受影响食段的课件停到复核完成，只有通用杂粮饭课件仍可发。",
        ],
        "blocks": [{"heading": "替代料合成食谱", "data": sub}],
    })

    rl = report["recipe_reduced_license"]
    sections.append({
        "title": "四、合格履历 + 只缩减授课人许可：现场查课件是否已发",
        "paragraphs": [
            "沿用合格履历，仅把授课人课件许可收窄到不含儿童营养餐。"
            "食谱本身仍合格，但儿童营养餐课件在现场发放口查为“未发”。",
        ],
        "blocks": [{"heading": "缩减许可后的合成食谱", "data": rl},
                   {"heading": "实际课入口发放查询", "data": report["routes"]["route_per_segment"]["entrance_query"]}],
    })

    routes = report["routes"]
    sections.append({
        "title": "五、甲班旧承诺 vs 邻里班新版：选定路线与停发/可领清单",
        "paragraphs": [
            "甲班的旧菜谱使用承诺已发（四食段均已交付）；邻里班接受当天实做的新版。",
            "开课前只够复核一次（已复核 B-ELDER-SUB-01）；儿童营养餐的替代料 "
            "B-CHILD-SUB-01 虽有可核记录，开课时仍未复核。",
            f"选定：{routes['chosen_route_label']}。已复核的老人软食、通用杂粮饭新版课件"
            "可在实际课入口领取；儿童营养餐停到复核完成，余下以甲班原可教内容履约。"
            "两条路线的新版覆盖不同，但都兑现甲班原有承诺。",
            f"复核完成后补做复核 B-CHILD-SUB-01，儿童营养餐课件随即恢复可领"
            f"（{'、'.join(routes['after_review']['claimable_at_entrance'])}），"
            "可见“停到复核完成”是有条件停发。",
        ],
        "tables": [{
            "caption": "两条路线对比（甲班原有承诺均兑现）",
            "headers": ["路线", "能否新增整份许可", "停止到复核完成的食段", "实际课入口可领"],
            "rows": [
                ["整份复做", "否（有未复核）" if not routes["route_whole"]["can_add_license"] else "是",
                 "、".join(routes["route_whole"]["halted_segments"]) or "—",
                 "（整份不放行）"],
                ["按独立食段（选定）", "—",
                 "、".join(routes["route_per_segment"]["halted_until_review"]) or "—",
                 "、".join(routes["route_per_segment"]["claimable_at_entrance"])],
            ],
        }, {
            "caption": "真实耗用的试做名额（按班级可查）",
            "headers": ["班级", "名额", "真实耗用", "剩余"],
            "rows": [[cid, q["quota"], q["used"], q["remaining"]]
                     for cid, q in report["quota_query"].items()],
        }],
    })
    return sections


def _render_transcript(report: dict[str, Any]) -> str:
    lines: list[str] = []
    add = lines.append
    add("# 教学厨房 · 真实交餐复盘食谱与示范课发放实录\n")
    add(f"生成时钟（脚本固定）：{report.get('clock','')}\n")
    for section in report.get("sections", []):
        add(f"## {section['title']}\n")
        for p in section.get("paragraphs", []):
            add(p + "\n")
        for t in section.get("tables", []):
            add(t.get("caption", "") + "\n")
            add("| " + " | ".join(t["headers"]) + " |")
            add("| " + " | ".join(["---"] * len(t["headers"])) + " |")
            for row in t["rows"]:
                add("| " + " | ".join(str(c) for c in row) + " |")
            add("")
        for b in section.get("blocks", []):
            add(f"**{b.get('heading','')}**\n")
            import json
            add("```json")
            add(json.dumps(b.get("data", {}), ensure_ascii=False, indent=2, default=str))
            add("```\n")
    add("## 附：自动核验\n")
    for c in report.get("checks", []):
        add(f"- [{'PASS' if c['ok'] else 'FAIL'}] {c['name']}")
    add("")
    return "\n".join(lines)
