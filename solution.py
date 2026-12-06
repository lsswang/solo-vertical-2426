"""顶层便捷 API（隐藏实现包名，便于外部脚本/评测直接 import）。

典型用法：

    from solution import ConversionWindow, CharityShop, run_demo

    report = run_demo("output")
"""

from meal_vouchers import (  # noqa: F401
    BatchItemResult,
    CaseResult,
    CharityShop,
    ConversionRecord,
    ConversionWindow,
    Disposition,
    DonationApproval,
    ExchangeConfirmation,
    NewVoucher,
    OldVoucher,
    PortionLot,
    Route,
    ShiftRunner,
    SplitDevice,
    TableOrder,
    VoucherError,
    evaluate_order,
    run_split_batch,
    run_whole_batch,
)
from meal_vouchers.scenarios import run_acceptance_shift, run_batch_100, run_demo
from meal_vouchers.recipe import (  # noqa: F401
    BatchRegistry,
    IngredientBatch,
    RecipeHistory,
    build_recipe_history,
    sign_trial_class_input,
    verify_trial_class_input,
)
from meal_vouchers.teaching import (  # noqa: F401
    ClassCommitment,
    InstructorLicense,
    TeachingDesk,
)
from meal_vouchers.teaching_scenarios import run_teaching_lesson  # noqa: F401

__all__ = [
    "ConversionWindow", "ConversionRecord", "CharityShop", "SplitDevice",
    "ShiftRunner", "CaseResult", "BatchItemResult",
    "evaluate_order", "run_split_batch", "run_whole_batch",
    "Disposition", "DonationApproval", "ExchangeConfirmation", "NewVoucher",
    "OldVoucher", "PortionLot", "Route", "TableOrder", "VoucherError",
    "run_demo", "run_acceptance_shift", "run_batch_100",
    # 复盘食谱 / 教学台
    "BatchRegistry", "IngredientBatch", "RecipeHistory",
    "build_recipe_history", "sign_trial_class_input", "verify_trial_class_input",
    "ClassCommitment", "InstructorLicense", "TeachingDesk",
    "run_teaching_lesson",
]


if __name__ == "__main__":  # python3 solution.py -> 运行全流程演示
    import sys

    from meal_vouchers.cli import main

    raise SystemExit(main(sys.argv[1:] or ["demo"]))
