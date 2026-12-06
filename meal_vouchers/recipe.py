"""复盘食谱：从**真实交餐**的已领取簿派生“菜谱履历”，并签署可作试课输入的记录。

题目语义映射（教学厨房 <-> 公益店餐券）：

- 名册里的苗谱只代表“承诺”：NewVoucher / holder_view 是承诺，候补桌未必真领到餐；
- 菜谱履历只来自“真实交餐”：已领取簿 ClaimRecord 才落进 RecipeHistory，
  未交餐的分份（候补/待补）一律不进入履历；
- 餐端补绑定：每条真实交餐按“来源旧号”重新绑定到当次**实际使用原料批**
  与**被替代成分**——换发链上换出的子券与母券共享来源旧号，因此换发后仍能正确补绑定；
- 试课输入记录：按真实交餐的份次，签署一份 TeachingDesk 可直接消费的记录（含摘要）。

本模块纯标准库、确定性：履历与签名只由输入（真实交餐 + 绑定表 + 批次登记）决定。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Iterable

# 原料批复核状态
VERIFIED = "verified"        # 已复核：可试做、可发课件
UNREVIEWED = "unreviewed"    # 未复核：仅可试做（试做即评估），不可发课件
QUARANTINED = "quarantined"  # 隔离：不可试做、不可发

REVIEW_LABELS = {
    VERIFIED: "已复核",
    UNREVIEWED: "未复核",
    QUARANTINED: "已隔离",
}


@dataclass
class IngredientBatch:
    """一批实际原料。若为替代料，supersedes 指向它替代的原批。"""

    batch_id: str
    component: str
    review_state: str = UNREVIEWED
    supersedes: str | None = None  # 非空表示本批是替代料，替代该原批
    note: str = ""

    @property
    def is_substitute(self) -> bool:
        return self.supersedes is not None

    def is_verified(self) -> bool:
        return self.review_state == VERIFIED

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id, "component": self.component,
            "review_state": self.review_state,
            "review_label": REVIEW_LABELS.get(self.review_state, self.review_state),
            "supersedes": self.supersedes, "is_substitute": self.is_substitute,
            "note": self.note,
        }


class BatchRegistry:
    """原料批登记册：教学台凭此查询实际批次与复核状态（可在复核后更新状态）。"""

    def __init__(self) -> None:
        self._batches: dict[str, IngredientBatch] = {}

    def register(self, batch: IngredientBatch) -> IngredientBatch:
        self._batches[batch.batch_id] = batch
        return batch

    def register_dict(self, d: dict[str, Any]) -> IngredientBatch:
        return self.register(IngredientBatch(
            batch_id=str(d["batch_id"]),
            component=str(d["component"]),
            review_state=str(d.get("review_state", UNREVIEWED)),
            supersedes=d.get("supersedes"),
            note=str(d.get("note", "")),
        ))

    def get(self, batch_id: str) -> IngredientBatch:
        if batch_id not in self._batches:
            raise KeyError(f"未登记原料批：{batch_id}")
        return self._batches[batch_id]

    def set_review_state(self, batch_id: str, state: str) -> IngredientBatch:
        if state not in REVIEW_LABELS:
            raise ValueError(f"未知复核状态：{state}")
        batch = self.get(batch_id)
        batch.review_state = state
        return batch

    def batches(self) -> list[IngredientBatch]:
        return [self._batches[k] for k in sorted(self._batches)]

    def to_dict(self) -> list[dict[str, Any]]:
        return [b.to_dict() for b in self.batches()]


@dataclass
class PortionUse:
    """一份真实交出的餐，补绑定到实际原料批与被替代成分。"""

    lot_id: str
    order_id: str
    banquet_code: str
    credential_no: str
    source_old_no: str
    donation_id: str
    scope: str
    component: str
    actual_batch_id: str
    substituted_for: str | None
    review_state: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "lot_id": self.lot_id, "order_id": self.order_id,
            "banquet_code": self.banquet_code, "credential_no": self.credential_no,
            "source_old_no": self.source_old_no, "donation_id": self.donation_id,
            "scope": self.scope, "component": self.component,
            "actual_batch_id": self.actual_batch_id,
            "substituted_for": self.substituted_for,
            "review_state": self.review_state,
            "review_label": REVIEW_LABELS.get(self.review_state, self.review_state),
        }


def build_recipe_history(claims: Iterable[Any], registry: BatchRegistry,
                         production_id: str,
                         component_by_old: dict[str, str],
                         binding: dict[str, str],
                         clock: str = "") -> "RecipeHistory":
    """只从**真实交餐**（ClaimRecord）派生履历；承诺/候补份不入账。

    binding: 来源旧号 -> 实际使用原料批（补绑定表；可指向替代料）。
    component_by_old: 来源旧号 -> 该份对应的食段/成分。
    """
    uses: list[PortionUse] = []
    for claim in claims:
        old = claim.source_old_no
        if old not in binding:
            raise KeyError(f"真实交餐来源旧号 {old} 缺少原料批补绑定")
        batch = registry.get(binding[old])
        component = component_by_old.get(old, batch.component)
        uses.append(PortionUse(
            lot_id=claim.lot_id, order_id=claim.order_id,
            banquet_code=claim.banquet_code, credential_no=claim.credential_no,
            source_old_no=old, donation_id=claim.donation_id, scope=claim.scope,
            component=component, actual_batch_id=batch.batch_id,
            substituted_for=batch.supersedes,
            review_state=batch.review_state,
        ))
    return RecipeHistory(production_id=production_id, uses=uses, clock=clock)


@dataclass
class RecipeHistory:
    """菜谱履历：全部由真实交餐构成，附带实际原料批与被替代成分清单。"""

    production_id: str
    uses: list[PortionUse]
    clock: str = ""

    def portion_count(self) -> int:
        return len(self.uses)

    def actual_batch_ids(self) -> list[str]:
        return sorted({u.actual_batch_id for u in self.uses})

    def components(self) -> list[str]:
        return sorted({u.component for u in self.uses})

    def substituted_components(self) -> list[dict[str, Any]]:
        out = []
        for u in self.uses:
            if u.substituted_for is not None:
                out.append({
                    "component": u.component,
                    "actual_batch_id": u.actual_batch_id,
                    "substituted_for": u.substituted_for,
                    "source_old_no": u.source_old_no,
                })
        return out

    def unreviewed_batches(self) -> list[str]:
        return sorted({u.actual_batch_id for u in self.uses
                       if u.review_state != VERIFIED})

    def is_qualified(self) -> bool:
        """全部真实原料批均已复核。"""
        return all(u.review_state == VERIFIED for u in self.uses)

    def to_dict(self) -> dict[str, Any]:
        return {
            "production_id": self.production_id,
            "portion_count": self.portion_count(),
            "components": self.components(),
            "actual_batches": self.actual_batch_ids(),
            "substituted_components": self.substituted_components(),
            "unreviewed_batches": self.unreviewed_batches(),
            "qualified": self.is_qualified(),
            "uses": [u.to_dict() for u in self.uses],
        }


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


@dataclass
class TrialClassInputRecord:
    """可作为试课输入的记录：按真实交餐的份次签署，含可校验摘要。"""

    record_id: str
    production_id: str
    class_id: str
    signed_by: str
    signed_at: str
    uses: list[dict[str, Any]]
    actual_batches: list[str]
    substituted_components: list[dict[str, Any]]
    digest: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "production_id": self.production_id,
            "class_id": self.class_id,
            "portion_count": len(self.uses),
            "signed_by": self.signed_by,
            "signed_at": self.signed_at,
            "actual_batches": self.actual_batches,
            "substituted_components": self.substituted_components,
            "digest": self.digest,
            "uses": self.uses,
        }


def _record_body(record_id: str, production_id: str, class_id: str,
                 uses: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "record_id": record_id, "production_id": production_id,
        "class_id": class_id, "uses": uses,
    }


def sign_trial_class_input(history: RecipeHistory, class_id: str,
                           signed_by: str = "SHOP-CLERK",
                           clock: str = "") -> TrialClassInputRecord:
    """按真实交餐的份次签署一份试课输入记录（份数即真实交餐份数）。"""
    uses = [u.to_dict() for u in history.uses]
    record_id = f"TCI-{history.production_id}-{class_id}"
    body = _record_body(record_id, history.production_id, class_id, uses)
    digest = _digest(body)
    return TrialClassInputRecord(
        record_id=record_id,
        production_id=history.production_id,
        class_id=class_id,
        signed_by=signed_by,
        signed_at=clock or history.clock,
        uses=uses,
        actual_batches=history.actual_batch_ids(),
        substituted_components=history.substituted_components(),
        digest=digest,
    )


def verify_trial_class_input(record: TrialClassInputRecord | dict[str, Any]) -> bool:
    """重算摘要，确认记录未被篡改（试课输入的可查性/不可否认性）。"""
    d = record if isinstance(record, dict) else record.to_dict()
    body = _record_body(d["record_id"], d["production_id"], d["class_id"], d["uses"])
    return _digest(body) == d["digest"]
