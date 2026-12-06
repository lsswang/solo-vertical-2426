"""教学台：消费“试课输入记录”，按本班承诺 + 讲师配方使用范围 + 独立试做名额，
实际生成第二天可发的**合成食谱**与**可查试做结果**，并给出**课件**（讲义）的
按食段发放裁决。

关键区分（题目要求“固定教师权限时试做/发课件不同”）：

- **试做**：教学台按名额真实试做并留痕；未复核的替代料**可以试做**（试做本身就是
  对原料的评估），只要本班名额未用尽、记录真实有效即可。
- **发课件**：只有该食段的实际原料批**已复核**、且**授课人许可**覆盖该食段时，
  才在该食段的入口真实发放。未复核 -> 停到复核完成；许可被缩减 -> 即便食谱合格
  也不发。

“真实耗用的试做名额”按试做结果条数统计（承诺不算耗用），随时可查。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .recipe import (
    REVIEW_LABELS,
    VERIFIED,
    RecipeHistory,
    TrialClassInputRecord,
    verify_trial_class_input,
)

# 课件未发放原因码
HOLD_BATCH_UNREVIEWED = "BATCH_UNREVIEWED"
HOLD_LICENSE_RESTRICTED = "LICENSE_RESTRICTED"
HOLD_NOT_PROVISIONED = "NOT_IN_COMMITMENT"

HOLD_TEXT = {
    HOLD_BATCH_UNREVIEWED: "实际原料批未复核，停到复核完成",
    HOLD_LICENSE_RESTRICTED: "授课人许可未覆盖该食段",
    HOLD_NOT_PROVISIONED: "该食段不在本班承诺范围内",
}


class TeachingError(Exception):
    """教学台业务错误基类。"""


class RecordInvalidError(TeachingError):
    """试课输入记录摘要校验失败（被篡改或不是真实交餐签署）。"""


class QuotaExhaustedError(TeachingError):
    """本班独立试做名额已用尽。"""


class NoEligibleSegmentsError(TeachingError):
    """记录中没有任何满足本班承诺与讲师范围的食段。"""


class UnknownClassError(TeachingError):
    pass


class UnknownInstructorError(TeachingError):
    pass


@dataclass
class ClassCommitment:
    """本班承诺：承诺覆盖哪些食段；已发放过哪些旧课件（如甲班旧菜谱）。"""

    class_id: str
    name: str = ""
    committed_segments: list[str] = field(default_factory=list)
    delivered_segments: list[str] = field(default_factory=list)
    issued_lectureware: list[str] = field(default_factory=list)
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "class_id": self.class_id, "name": self.name,
            "committed_segments": list(self.committed_segments),
            "delivered_segments": list(self.delivered_segments),
            "issued_lectureware": list(self.issued_lectureware),
            "note": self.note,
        }


@dataclass
class InstructorLicense:
    """授课人许可：可用的配方食段（allowed_segments）与可发课件的食段
    （lectureware_segments）。只缩减后者即可出现“食谱合格但课件不发”。"""

    instructor_id: str
    allowed_segments: list[str] = field(default_factory=list)
    lectureware_segments: list[str] = field(default_factory=list)
    note: str = ""

    def allows_recipe(self, segment: str) -> bool:
        return segment in self.allowed_segments

    def allows_lectureware(self, segment: str) -> bool:
        return segment in self.lectureware_segments

    def to_dict(self) -> dict[str, Any]:
        return {
            "instructor_id": self.instructor_id,
            "allowed_segments": list(self.allowed_segments),
            "lectureware_segments": list(self.lectureware_segments),
            "note": self.note,
        }


@dataclass
class TrialResult:
    """一次真实试做：可查，是“真实耗用名额”的唯一依据。"""

    trial_id: str
    class_id: str
    instructor_id: str
    record_id: str
    production_id: str
    segments: list[str]
    actual_batches: list[str]
    qualified: bool
    at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "trial_id": self.trial_id, "class_id": self.class_id,
            "instructor_id": self.instructor_id, "record_id": self.record_id,
            "production_id": self.production_id, "segments": list(self.segments),
            "actual_batches": list(self.actual_batches),
            "qualified": self.qualified, "at": self.at,
        }


@dataclass
class SyntheticRecipe:
    """教学台实际生成的“第二天可发”合成食谱（由试做产生）。"""

    recipe_id: str
    class_id: str
    instructor_id: str
    source_record_id: str
    production_id: str
    segments: list[str]
    uses: list[dict[str, Any]]
    actual_batches: list[str]
    qualified: bool
    trial_id: str
    at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "recipe_id": self.recipe_id, "class_id": self.class_id,
            "instructor_id": self.instructor_id,
            "source_record_id": self.source_record_id,
            "production_id": self.production_id,
            "segments": list(self.segments),
            "portion_count": len(self.uses),
            "actual_batches": list(self.actual_batches),
            "qualified": self.qualified,
            "trial_id": self.trial_id,
            "at": self.at,
            "uses": list(self.uses),
        }


@dataclass
class LecturewareIssuance:
    """一条食段课件的真实发放记录（发放点=实际课入口）。"""

    issuance_id: str
    recipe_id: str
    class_id: str
    segment: str
    point: str
    at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "issuance_id": self.issuance_id, "recipe_id": self.recipe_id,
            "class_id": self.class_id, "segment": self.segment,
            "point": self.point, "at": self.at,
        }


class TeachingDesk:
    def __init__(self, clock: str = "") -> None:
        self.clock = clock
        self.classes: dict[str, ClassCommitment] = {}
        self.instructors: dict[str, InstructorLicense] = {}
        self.trial_quota: dict[str, int] = {}      # class_id -> 名额；未设=不限
        self.trials: list[TrialResult] = []
        self.recipes: dict[str, SyntheticRecipe] = {}
        self.issuances: list[LecturewareIssuance] = []
        self._trial_seq = 0
        self._recipe_seq = 0
        self._issuance_seq = 0

    # ------------------------------------------------------------- 登记
    def register_class(self, commitment: ClassCommitment) -> ClassCommitment:
        self.classes[commitment.class_id] = commitment
        return commitment

    def register_instructor(self, license_: InstructorLicense) -> InstructorLicense:
        self.instructors[license_.instructor_id] = license_
        return license_

    def set_trial_quota(self, class_id: str, quota: int) -> None:
        if quota < 0:
            raise ValueError("试做名额不能为负")
        self.trial_quota[class_id] = int(quota)

    def _class(self, class_id: str) -> ClassCommitment:
        if class_id not in self.classes:
            raise UnknownClassError(f"教学台未登记班级：{class_id}")
        return self.classes[class_id]

    def _instructor(self, instructor_id: str) -> InstructorLicense:
        if instructor_id not in self.instructors:
            raise UnknownInstructorError(f"教学台未登记授课人：{instructor_id}")
        return self.instructors[instructor_id]

    # ------------------------------------------------------------- 名额查询
    def trial_used(self, class_id: str) -> int:
        return sum(1 for t in self.trials if t.class_id == class_id)

    def trial_remaining(self, class_id: str) -> int | None:
        if class_id not in self.trial_quota:
            return None
        return self.trial_quota[class_id] - self.trial_used(class_id)

    def trial_results(self, class_id: str | None = None) -> list[TrialResult]:
        if class_id is None:
            return list(self.trials)
        return [t for t in self.trials if t.class_id == class_id]

    def trial_report(self, class_id: str | None = None) -> dict[str, Any]:
        return {
            "class_id": class_id,
            "quota": self.trial_quota.get(class_id),
            "used": self.trial_used(class_id) if class_id else len(self.trials),
            "remaining": self.trial_remaining(class_id) if class_id else None,
            "results": [t.to_dict() for t in self.trial_results(class_id)],
        }

    # ------------------------------------------------------------- 试做/合成食谱
    def make_synthetic_recipe(self, record: TrialClassInputRecord,
                              class_id: str, instructor_id: str,
                              at: str | None = None) -> SyntheticRecipe:
        """消费一份真实交餐签署的记录，试做并产出第二日可发的合成食谱。

        食段由三方决定：本班承诺 ∩ 讲师配方使用范围 ∩ 记录真实食段。
        试做成功即真实耗用本班一个名额（未设名额视为不限）。
        未复核的替代料**允许试做**——试做即对原料的评估。
        """
        if not verify_trial_class_input(record):
            raise RecordInvalidError(
                f"试做输入记录 {record.record_id} 摘要校验失败：非真实交餐签署或被篡改")
        cls = self._class(class_id)
        inst = self._instructor(instructor_id)
        if not record.uses:
            raise RecordInvalidError(
                f"试做输入记录 {record.record_id} 不含任何真实交餐份次")

        remaining = self.trial_remaining(class_id)
        if remaining is not None and remaining <= 0:
            raise QuotaExhaustedError(
                f"本班 {class_id} 独立试做名额 {self.trial_quota[class_id]} 已用尽")

        record_segments = {u["component"] for u in record.uses}
        eligible = sorted(
            s for s in record_segments
            if s in cls.committed_segments and inst.allows_recipe(s))
        if not eligible:
            raise NoEligibleSegmentsError(
                f"记录食段 {sorted(record_segments)} 与班级承诺 "
                f"{sorted(cls.committed_segments)} / 讲师范围 "
                f"{sorted(inst.allowed_segments)} 无交集")

        uses = [u for u in record.uses if u["component"] in eligible]
        batches = sorted({u["actual_batch_id"] for u in uses})
        qualified = all(u["review_state"] == VERIFIED for u in uses)

        self._trial_seq += 1
        trial = TrialResult(
            trial_id=f"TRY-{self._trial_seq:04d}", class_id=class_id,
            instructor_id=instructor_id, record_id=record.record_id,
            production_id=record.production_id, segments=eligible,
            actual_batches=batches, qualified=qualified,
            at=at or self.clock)
        self.trials.append(trial)

        self._recipe_seq += 1
        recipe = SyntheticRecipe(
            recipe_id=f"SYN-{self._recipe_seq:04d}", class_id=class_id,
            instructor_id=instructor_id, source_record_id=record.record_id,
            production_id=record.production_id, segments=eligible, uses=uses,
            actual_batches=batches, qualified=qualified, trial_id=trial.trial_id,
            at=at or self.clock)
        self.recipes[recipe.recipe_id] = recipe
        return recipe

    # ------------------------------------------------------------- 发课件裁决
    def lectureware_decisions(self, recipe_id: str) -> list[dict[str, Any]]:
        """逐食段裁决课件是否可发，并写明停发原因。"""
        recipe = self._recipe(recipe_id)
        inst = self._instructor(recipe.instructor_id)
        cls = self._class(recipe.class_id)
        decisions: list[dict[str, Any]] = []
        for segment in recipe.segments:
            seg_uses = [u for u in recipe.uses if u["component"] == segment]
            unreviewed = sorted({u["actual_batch_id"] for u in seg_uses
                                if u["review_state"] != VERIFIED})
            if segment not in cls.committed_segments:
                hold = HOLD_NOT_PROVISIONED
            elif unreviewed:
                hold = HOLD_BATCH_UNREVIEWED
            elif not inst.allows_lectureware(segment):
                hold = HOLD_LICENSE_RESTRICTED
            else:
                hold = None
            decisions.append({
                "segment": segment,
                "issued": hold is None,
                "hold_reason": hold,
                "hold_text": HOLD_TEXT.get(hold, "") if hold else "",
                "actual_batches": sorted({u["actual_batch_id"] for u in seg_uses}),
                "unreviewed_batches": unreviewed,
            })
        return decisions

    def issue_lectureware(self, recipe_id: str,
                          point: str = "实际课入口",
                          at: str | None = None) -> list[dict[str, Any]]:
        """在发放点按食段真实发放课件；不可发的食段留痕停发，返回逐段裁决。"""
        decisions = self.lectureware_decisions(recipe_id)
        recipe = self._recipe(recipe_id)
        for d in decisions:
            if d["issued"] and not self._already_issued(recipe_id, d["segment"]):
                self._issuance_seq += 1
                self.issuances.append(LecturewareIssuance(
                    issuance_id=f"LWN-{self._issuance_seq:04d}", recipe_id=recipe_id,
                    class_id=recipe.class_id, segment=d["segment"], point=point,
                    at=at or self.clock))
                d["issuance_id"] = self.issuances[-1].issuance_id
        return decisions

    def _recipe(self, recipe_id: str) -> SyntheticRecipe:
        if recipe_id not in self.recipes:
            raise TeachingError(f"教学台无此合成食谱：{recipe_id}")
        return self.recipes[recipe_id]

    def _already_issued(self, recipe_id: str, segment: str) -> bool:
        return any(i.recipe_id == recipe_id and i.segment == segment
                   for i in self.issuances)

    def lectureware_query(self, recipe_id: str,
                          point: str = "实际课入口") -> dict[str, Any]:
        """现场查询：哪些食段课件已在发放点真实领取。"""
        recipe = self._recipe(recipe_id)
        decisions = self.lectureware_decisions(recipe_id)
        for d in decisions:
            d["picked_up"] = any(
                i.recipe_id == recipe_id and i.segment == d["segment"] and i.point == point
                for i in self.issuances)
        return {
            "recipe_id": recipe_id,
            "class_id": recipe.class_id,
            "qualified": recipe.qualified,
            "point": point,
            "segments": decisions,
            "issued_segments": [d["segment"] for d in decisions if d["picked_up"]],
            "held_segments": [d["segment"] for d in decisions if not d["picked_up"]],
        }

    def issued_lectureware_for_class(self, class_id: str) -> list[dict[str, Any]]:
        return [i.to_dict() for i in self.issuances if i.class_id == class_id]

    # ------------------------------------------------------------- 报告
    def to_dict(self) -> dict[str, Any]:
        return {
            "classes": [c.to_dict() for c in self.classes.values()],
            "instructors": [i.to_dict() for i in self.instructors.values()],
            "trial_quota": dict(self.trial_quota),
            "trials": [t.to_dict() for t in self.trials],
            "recipes": [r.to_dict() for r in self.recipes.values()],
            "issuances": [i.to_dict() for i in self.issuances],
        }
