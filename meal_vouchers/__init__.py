"""社区餐券转换与公益店兑付系统（纯标准库）。

公开入口：
- ConversionWindow   转换窗口：收旧券/捐款批准范围/兑换确认，签发带源新券
- CharityShop       公益店：宴席、餐位、已领取簿、设备、交餐/换发/待补
- ShiftRunner       班次办理编排
- run_demo          运行题目全部情景并产出 output/ 报告
"""

from .conversion import ConversionWindow, ConversionRecord
from .engine import (
    BatchItemResult,
    CaseResult,
    OrderEvaluation,
    ShiftRunner,
    assign_lots_to_banquets,
    evaluate_order,
    run_split_batch,
    run_whole_batch,
)
from .model import (
    Banquet,
    ClaimRecord,
    Disposition,
    DonationApproval,
    ExchangeConfirmation,
    NewVoucher,
    OldVoucher,
    PendingRecord,
    PortionLot,
    ReissueRecord,
    Route,
    SCOPE_ALL,
    TableOrder,
    VoucherError,
)
from .shop import CharityShop, SplitDevice
from .recipe import (
    BatchRegistry,
    IngredientBatch,
    RecipeHistory,
    PortionUse,
    TrialClassInputRecord,
    build_recipe_history,
    sign_trial_class_input,
    verify_trial_class_input,
    VERIFIED as BATCH_VERIFIED,
    UNREVIEWED as BATCH_UNREVIEWED,
    QUARANTINED as BATCH_QUARANTINED,
)
from .teaching import (
    ClassCommitment,
    InstructorLicense,
    TeachingDesk,
    SyntheticRecipe,
    TrialResult,
    LecturewareIssuance,
    TeachingError,
    RecordInvalidError,
    QuotaExhaustedError,
    NoEligibleSegmentsError,
)
from .teaching_scenarios import (
    DEFAULT_TEACHING_LESSON,
    load_teaching_lesson,
    run_teaching_lesson,
)

__version__ = "1.0.0"

__all__ = [
    "ConversionWindow", "ConversionRecord",
    "CharityShop", "SplitDevice",
    "ShiftRunner", "CaseResult", "OrderEvaluation", "BatchItemResult",
    "evaluate_order", "assign_lots_to_banquets",
    "run_split_batch", "run_whole_batch",
    "Banquet", "ClaimRecord", "Disposition", "DonationApproval",
    "ExchangeConfirmation", "NewVoucher", "OldVoucher", "PendingRecord",
    "PortionLot", "ReissueRecord", "Route", "SCOPE_ALL", "TableOrder",
    "VoucherError", "__version__",
    # 复盘食谱 / 教学台
    "BatchRegistry", "IngredientBatch", "RecipeHistory", "PortionUse",
    "TrialClassInputRecord", "build_recipe_history", "sign_trial_class_input",
    "verify_trial_class_input", "BATCH_VERIFIED", "BATCH_UNREVIEWED",
    "BATCH_QUARANTINED", "ClassCommitment", "InstructorLicense", "TeachingDesk",
    "SyntheticRecipe", "TrialResult", "LecturewareIssuance", "TeachingError",
    "RecordInvalidError", "QuotaExhaustedError", "NoEligibleSegmentsError",
    "DEFAULT_TEACHING_LESSON", "load_teaching_lesson", "run_teaching_lesson",
]
