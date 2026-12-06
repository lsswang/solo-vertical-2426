import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meal_vouchers.recipe import (
    BatchRegistry,
    IngredientBatch,
    VERIFIED,
    UNREVIEWED,
    build_recipe_history,
    sign_trial_class_input,
    verify_trial_class_input,
)
from meal_vouchers.teaching import (
    ClassCommitment,
    InstructorLicense,
    TeachingDesk,
    NoEligibleSegmentsError,
    QuotaExhaustedError,
    RecordInvalidError,
    HOLD_BATCH_UNREVIEWED,
    HOLD_LICENSE_RESTRICTED,
)
from meal_vouchers.teaching_scenarios import (
    DEFAULT_TEACHING_LESSON,
    run_teaching_lesson,
)
from meal_vouchers.scenarios import DEFAULT_ACCEPTANCE_CONFIG, run_acceptance_shift


class FakeClaim:
    def __init__(self, lot_id, order_id, banquet_code, credential_no,
                 source_old_no, donation_id, scope):
        self.lot_id = lot_id
        self.order_id = order_id
        self.banquet_code = banquet_code
        self.credential_no = credential_no
        self.source_old_no = source_old_no
        self.donation_id = donation_id
        self.scope = scope


def claims_fixture():
    return [
        FakeClaim("NV-A#P1", "T1", "ELDER", "NV-A", "OLD-A1", "D-E", "ELDER"),
        FakeClaim("NV-A#P2", "T1", "ELDER", "NV-A", "OLD-A2", "D-ALL", "ALL"),
        FakeClaim("NV-B-S1#P1", "T2", "CHILDREN", "NV-B-S1", "OLD-B1", "D-C", "CHILDREN"),
    ]


class TestRecipeHistory(unittest.TestCase):
    def _registry(self):
        reg = BatchRegistry()
        reg.register(IngredientBatch("B-E", "ELDER", VERIFIED))
        reg.register(IngredientBatch("B-C", "CHILD", UNREVIEWED))
        reg.register(IngredientBatch("B-E-SUB", "ELDER", UNREVIEWED,
                                     supersedes="B-E"))
        return reg

    def test_history_only_from_real_claims_and_bound_to_batches(self):
        reg = self._registry()
        hist = build_recipe_history(
            claims_fixture(), reg, "PROD-1",
            component_by_old={"OLD-A1": "ELDER", "OLD-A2": "SIDE", "OLD-B1": "CHILD"},
            binding={"OLD-A1": "B-E", "OLD-A2": "B-E", "OLD-B1": "B-C"})
        self.assertEqual(hist.portion_count(), 3)
        # 分份来源旧号就是真实交餐来源
        self.assertEqual({u.source_old_no for u in hist.uses},
                         {"OLD-A1", "OLD-A2", "OLD-B1"})
        # 有未复核批 -> 整体不合格
        self.assertFalse(hist.is_qualified())
        self.assertEqual(hist.unreviewed_batches(), ["B-C"])

    def test_substitute_batch_records_substituted_component(self):
        reg = self._registry()
        hist = build_recipe_history(
            claims_fixture(), reg, "PROD-1",
            component_by_old={"OLD-A1": "ELDER", "OLD-A2": "SIDE", "OLD-B1": "CHILD"},
            binding={"OLD-A1": "B-E-SUB", "OLD-A2": "B-E", "OLD-B1": "B-C"})
        subs = hist.substituted_components()
        self.assertEqual(len(subs), 1)
        self.assertEqual(subs[0]["actual_batch_id"], "B-E-SUB")
        self.assertEqual(subs[0]["substituted_for"], "B-E")

    def test_missing_binding_raises(self):
        reg = self._registry()
        with self.assertRaises(KeyError):
            build_recipe_history(
                claims_fixture(), reg, "PROD-1",
                component_by_old={}, binding={"OLD-A1": "B-E"})

    def test_signed_record_roundtrip_and_tamper_detection(self):
        reg = self._registry()
        hist = build_recipe_history(
            claims_fixture(), reg, "PROD-1",
            component_by_old={"OLD-A1": "ELDER", "OLD-A2": "SIDE", "OLD-B1": "CHILD"},
            binding={"OLD-A1": "B-E", "OLD-A2": "B-E", "OLD-B1": "B-C"},
            clock="2026-12-02T18:00:00+08:00")
        rec = sign_trial_class_input(hist, "CLASS-1", clock="2026-12-02T18:00:00+08:00")
        self.assertTrue(verify_trial_class_input(rec))
        d = rec.to_dict()
        d["uses"][0]["component"] = "TAMPERED"
        self.assertFalse(verify_trial_class_input(d))


class TestTeachingDesk(unittest.TestCase):
    def _desk(self):
        desk = TeachingDesk()
        desk.register_class(ClassCommitment(
            "C1", committed_segments=["A", "B", "C"],
            delivered_segments=["A", "B", "C"]))
        desk.register_instructor(InstructorLicense(
            "I1", allowed_segments=["A", "B", "C"],
            lectureware_segments=["A", "B", "C"]))
        desk.set_trial_quota("C1", 2)
        return desk

    def _record(self, review_states, segments=("A", "B", "C")):
        reg = BatchRegistry()
        claims = [FakeClaim(f"L{i}", f"T{i}", "X", f"NV-{i}", f"OLD-{i}", "D", s)
                  for i, s in enumerate(segments)]
        for i, s in enumerate(segments):
            reg.register(IngredientBatch(f"B-{s}", s, review_states[s]))
        hist = build_recipe_history(
            claims, reg, "P", component_by_old={f"OLD-{i}": s for i, s in enumerate(segments)},
            binding={f"OLD-{i}": f"B-{s}" for i, s in enumerate(segments)})
        return sign_trial_class_input(hist, "C1")

    def test_qualified_recipe_issues_all_segments(self):
        desk = self._desk()
        rec = self._record({"A": VERIFIED, "B": VERIFIED, "C": VERIFIED})
        recipe = desk.make_synthetic_recipe(rec, "C1", "I1")
        self.assertTrue(recipe.qualified)
        decisions = desk.issue_lectureware(recipe.recipe_id)
        self.assertTrue(all(d["issued"] for d in decisions))

    def test_unreviewed_batch_blocks_lectureware_but_allows_trial(self):
        desk = self._desk()
        rec = self._record({"A": VERIFIED, "B": UNREVIEWED, "C": VERIFIED})
        recipe = desk.make_synthetic_recipe(rec, "C1", "I1")
        # 试做真实耗用了一个名额
        self.assertEqual(desk.trial_used("C1"), 1)
        decisions = desk.issue_lectureware(recipe.recipe_id)
        holds = {d["segment"]: d["hold_reason"] for d in decisions if not d["issued"]}
        self.assertEqual(holds, {"B": HOLD_BATCH_UNREVIEWED})

    def test_license_restriction_blocks_lectureware_even_if_qualified(self):
        desk = self._desk()
        desk.instructors["I1"].lectureware_segments = ["A", "C"]
        rec = self._record({"A": VERIFIED, "B": VERIFIED, "C": VERIFIED})
        recipe = desk.make_synthetic_recipe(rec, "C1", "I1")
        self.assertTrue(recipe.qualified)
        decisions = desk.issue_lectureware(recipe.recipe_id)
        holds = {d["segment"]: d["hold_reason"] for d in decisions if not d["issued"]}
        self.assertEqual(holds, {"B": HOLD_LICENSE_RESTRICTED})
        query = desk.lectureware_query(recipe.recipe_id)
        self.assertIn("B", query["held_segments"])
        self.assertIn("A", query["issued_segments"])

    def test_quota_is_truly_consumed(self):
        desk = self._desk()
        rec = self._record({"A": VERIFIED, "B": VERIFIED, "C": VERIFIED})
        desk.make_synthetic_recipe(rec, "C1", "I1")
        desk.make_synthetic_recipe(rec, "C1", "I1")
        self.assertEqual(desk.trial_remaining("C1"), 0)
        with self.assertRaises(QuotaExhaustedError):
            desk.make_synthetic_recipe(rec, "C1", "I1")

    def test_tampered_record_rejected(self):
        desk = self._desk()
        rec = self._record({"A": VERIFIED, "B": VERIFIED, "C": VERIFIED})
        d = rec.to_dict()
        d["uses"][0]["actual_batch_id"] = "B-OTHER"
        # 重建一个摘要不符的记录对象
        rec.uses = d["uses"]
        with self.assertRaises(RecordInvalidError):
            desk.make_synthetic_recipe(rec, "C1", "I1")

    def test_no_eligible_segment_raises(self):
        desk = self._desk()
        desk.classes["C1"].committed_segments = ["Z"]
        rec = self._record({"A": VERIFIED, "B": VERIFIED, "C": VERIFIED})
        with self.assertRaises(NoEligibleSegmentsError):
            desk.make_synthetic_recipe(rec, "C1", "I1")


class TestTeachingLessonEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.report = run_teaching_lesson(out_dir=cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_checks_pass(self):
        failed = [c for c in self.report["checks"] if not c["ok"]]
        self.assertEqual(failed, [],
                         msg=json.dumps(failed, ensure_ascii=False, default=str))

    def test_history_is_real_serving_only(self):
        rs = self.report["real_serving"]
        self.assertEqual(rs["claim_count"], 4)
        self.assertEqual(rs["excluded_promises"], ["OLD-C1", "OLD-C2"])
        self.assertEqual(self.report["qualified_history"]["portion_count"], 4)

    def test_qualified_recipe_all_segments_issued(self):
        self.assertTrue(self.report["recipe_qualified"]["qualified"])

    def test_substitute_recipe_unqualified_and_partially_held(self):
        sub = self.report["recipe_substitute"]
        self.assertFalse(sub["qualified"])
        self.assertEqual(set(sub["segments"]),
                         {"ELDER_MAIN", "GENERAL_SIDE", "CHILD_NUTRITION"})

    def test_two_routes_choices(self):
        r = self.report["routes"]
        self.assertTrue(r["legacy_honored"])
        self.assertFalse(r["route_whole"]["can_add_license"])
        self.assertEqual(r["halted_until_review"], ["儿童营养餐"])
        self.assertIn("老人软食", r["claimable_at_entrance"])
        self.assertIn("通用杂粮饭", r["claimable_at_entrance"])
        self.assertEqual(r["chosen_route"], "per_segment")

    def test_quota_query_reflects_trials(self):
        q = self.report["quota_query"]["CLASS-LIN"]
        self.assertEqual(q["used"], len(q["results"]))
        self.assertEqual(q["remaining"], q["quota"] - q["used"])

    def test_artifacts_written(self):
        self.assertTrue(os.path.exists(
            os.path.join(self.tmp.name, "teaching_report.json")))
        self.assertTrue(os.path.exists(
            os.path.join(self.tmp.name, "teaching_transcript.md")))

    def test_lesson_config_from_data_file(self):
        from meal_vouchers.teaching_scenarios import load_teaching_lesson
        from meal_vouchers.scenarios import DATA_DIR
        cfg = load_teaching_lesson(os.path.join(DATA_DIR, "teaching_lesson.json"))
        self.assertEqual(cfg["legacy_class"], "CLASS-JIA")
        self.assertEqual(cfg["new_class"], "CLASS-LIN")

    def test_live_shop_usable_across_runs(self):
        # keep_shop 返回真实已领取簿；再跑一次教学复习不依赖磁盘报告
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            r1 = run_teaching_lesson(out_dir=d1)
            r2 = run_teaching_lesson(out_dir=d2)
            self.assertEqual(r1["qualified_history"]["portion_count"],
                             r2["qualified_history"]["portion_count"])
            self.assertEqual(r1["checks"], r2["checks"])


if __name__ == "__main__":
    unittest.main()
