"""
モデル学習スクリプト

使い方:
  cd D:\code\keiba-prediction
  backend\.venv\Scripts\python scripts/train_model.py
  backend\.venv\Scripts\python scripts/train_model.py --target is_win

ポイント:
  - 時系列分割 (日付でtrain/val/test を分ける)
  - LightGBM 二値分類 (is_top3 or is_win)
  - 評価: AUC + レースごとの的中率
"""

import sys, io, argparse, logging
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

import numpy as np
import pandas as pd
import joblib
import lightgbm as lgb
from sklearn.metrics import roc_auc_score

from app.data.storage import init_db
from app.data.features_fast import build_feature_matrix_fast, FEATURE_COLUMNS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).parent.parent / "backend" / "models"
MODEL_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# 時系列分割
# ---------------------------------------------------------------------------

def time_split(df: pd.DataFrame, val_months: int = 1, test_months: int = 1):
    """
    日付で train / val / test を分割する。
    test  = 最新 test_months ヶ月
    val   = その前 val_months ヶ月
    train = 残り全て
    """
    df = df.sort_values("date")
    max_date = df["date"].max()

    test_start = max_date - pd.DateOffset(months=test_months)
    val_start = test_start - pd.DateOffset(months=val_months)

    train = df[df["date"] < val_start]
    val = df[(df["date"] >= val_start) & (df["date"] < test_start)]
    test = df[df["date"] >= test_start]

    logger.info(f"train: {len(train):,} ({train['date'].min().date()}〜{train['date'].max().date() if len(train) else '-'})")
    logger.info(f"val  : {len(val):,} ({val['date'].min().date() if len(val) else '-'}〜{val['date'].max().date() if len(val) else '-'})")
    logger.info(f"test : {len(test):,} ({test['date'].min().date() if len(test) else '-'}〜{test['date'].max().date() if len(test) else '-'})")
    return train, val, test


# ---------------------------------------------------------------------------
# 評価: レースごとの的中率
# ---------------------------------------------------------------------------

def race_hit_rate(df: pd.DataFrame, pred_col: str, target_col: str, top_n: int = 3) -> float:
    """
    各レースで確率上位 top_n 頭を選んだとき、
    実際に target_col=1 の馬が1頭以上含まれる割合。
    """
    hits = []
    for _, race in df.groupby("race_id"):
        top = race.nlargest(top_n, pred_col)
        hits.append(int(top[target_col].sum() > 0))
    return float(np.mean(hits))


def precision_at_k(df: pd.DataFrame, pred_col: str, target_col: str, k: int = 3) -> float:
    """各レースで上位k頭中、実際に target=1 の頭数の平均"""
    precisions = []
    for _, race in df.groupby("race_id"):
        top = race.nlargest(k, pred_col)
        precisions.append(top[target_col].mean())
    return float(np.mean(precisions))


# ---------------------------------------------------------------------------
# LightGBM パラメータ
# ---------------------------------------------------------------------------

LGB_PARAMS = {
    "objective": "binary",
    "metric": "auc",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_child_samples": 20,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 5,
    "lambda_l1": 0.1,
    "lambda_l2": 0.1,
    "verbose": -1,
    "random_state": 42,
}


# ---------------------------------------------------------------------------
# 学習
# ---------------------------------------------------------------------------

def train(target: str = "is_top3"):
    init_db()
    logger.info("特徴量を生成中...")
    df = build_feature_matrix_fast()
    logger.info(f"総エントリー数: {len(df):,} / {df['race_id'].nunique():,} レース")

    # 欠損の多い行は除外（horse_n_races = 0 は初出走馬 → 全特徴量がNaN）
    # LightGBMはNaNをそのまま扱えるので除外不要だが、初出走は予測が難しい
    # → そのまま残して LightGBM に任せる

    train_df, val_df, test_df = time_split(df)

    if len(train_df) == 0:
        logger.error("学習データが空です。データを追加収集してください。")
        return

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df[target]
    X_val = val_df[FEATURE_COLUMNS] if len(val_df) else X_train.iloc[:0]
    y_val = val_df[target] if len(val_df) else y_train.iloc[:0]

    dtrain = lgb.Dataset(X_train, label=y_train)
    dval = lgb.Dataset(X_val, label=y_val, reference=dtrain) if len(val_df) else None

    callbacks = [lgb.log_evaluation(50), lgb.early_stopping(50, verbose=True)]

    logger.info(f"学習開始 (target={target})")
    model = lgb.train(
        LGB_PARAMS,
        dtrain,
        num_boost_round=500,
        valid_sets=[dtrain, dval] if dval else [dtrain],
        valid_names=["train", "val"] if dval else ["train"],
        callbacks=callbacks,
    )

    # ---- 評価 ----
    for split_name, split_df in [("val", val_df), ("test", test_df)]:
        if len(split_df) == 0:
            continue
        X = split_df[FEATURE_COLUMNS]
        y = split_df[target]
        preds = model.predict(X)

        split_df = split_df.copy()
        split_df["pred"] = preds

        auc = roc_auc_score(y, preds)
        hit = race_hit_rate(split_df, "pred", target, top_n=3)
        prec = precision_at_k(split_df, "pred", target, k=3)

        logger.info(f"[{split_name}] AUC={auc:.4f}  hit_rate(top3)={hit:.3f}  precision@3={prec:.3f}")

    # ---- 特徴量重要度 ----
    imp = pd.Series(model.feature_importance("gain"), index=FEATURE_COLUMNS)
    print("\n--- 特徴量重要度 (上位15) ---")
    print(imp.sort_values(ascending=False).head(15).round(1).to_string())

    # ---- 保存 ----
    model_path = MODEL_DIR / f"lgbm_{target}.pkl"
    joblib.dump(model, model_path)
    logger.info(f"モデル保存: {model_path}")

    return model


# ---------------------------------------------------------------------------
# メイン
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["is_top3", "is_win"], default="is_top3",
                        help="予測対象 (default: is_top3)")
    args = parser.parse_args()
    train(target=args.target)
