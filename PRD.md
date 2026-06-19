# PRD: 競馬予測アプリ

## 概要

機械学習（LightGBM）を用いて JRA 競馬レースの着順（1着・3着以内）を予測する Web アプリケーション。過去レースデータを自動収集・学習し、出馬表から各馬の複勝確率と予測着順をユーザーに提供する。

---

## ゴール

| 指標 | 目標値 |
|---|---|
| 3着内的中率（hit_rate@3） | 70% 以上 |
| Validation AUC | 0.65 以上 |
| 予測レスポンス | 3秒以内 |

---

## ユーザーストーリー

1. **予測する** — レースID を入力し「予測実行」を押すと、全出走馬の複勝確率が高い順に表示される
2. **過去レースを確認する** — 日付・競馬場でレースを絞り込み、結果と予測精度を振り返る
3. **データを更新する** — 開催日翌日にスクレイパーを実行し、新しいレース結果をDBに追加してモデルを再学習する

---

## システム構成

```
keiba-prediction/
├── backend/                  # Python / FastAPI
│   ├── app/
│   │   ├── main.py           # FastAPI エントリーポイント
│   │   ├── api/
│   │   │   ├── races.py      # レース情報 API
│   │   │   └── predictions.py# 予測 API
│   │   ├── data/
│   │   │   ├── scraper.py    # netkeiba スクレイパー
│   │   │   ├── storage.py    # SQLite DAO
│   │   │   ├── features.py   # 特徴量定義・生データ読み込み
│   │   │   └── features_fast.py # 特徴量生成（高速版）
│   │   └── models/
│   │       └── predictor.py  # 学習済みモデルのラッパー
│   ├── models/               # 保存済みモデル (.pkl)
│   └── requirements.txt
├── frontend/                 # React / Vite
│   └── src/
│       ├── pages/
│       │   ├── RaceList.jsx  # レース一覧・ID入力
│       │   └── RaceDetail.jsx# 予測実行・結果表示
│       └── components/
│           └── PredictionTable.jsx
├── data/
│   └── keiba.db              # SQLite データベース
├── scripts/
│   ├── collect_data.py       # データ収集 CLI
│   ├── train_model.py        # モデル学習 CLI
│   ├── check_db.py           # DB 状況確認
│   └── check_features.py     # 特徴量確認
└── PRD.md                    # 本ファイル
```

---

## データパイプライン

### 1. データ収集

- **ソース**: db.netkeiba.com（EUC-JP, レート制限 2秒/リクエスト）
- **収集単位**: レースID（12桁）ごとに結果テーブルをスクレイプ
- **保存先**: SQLite（`data/keiba.db`）

**テーブル構成:**

| テーブル | 主要カラム |
|---|---|
| races | race_id, date, venue, distance, surface, grade, weather, track_cond |
| horses | horse_id, name, sex |
| jockeys | jockey_id, name |
| trainers | trainer_id, name |
| entries | race_id, horse_id, finish_pos, odds, weight_carry, horse_weight, last3f, corner_pos |

### 2. 特徴量エンジニアリング（41特徴量）

全特徴量は「対象レース日より前のデータのみ」から計算（データ漏洩防止）。

| カテゴリ | 特徴量 | 説明 |
|---|---|---|
| レース条件 | distance, surface_code, direction_code, grade_code, weather_code, track_cond_code, venue_code | レース設定を数値化 |
| エントリー | age, sex_code, weight_carry, horse_weight, horse_weight_diff, horse_number, gate_number | 出走馬の基本情報 |
| 馬の全体成績 | horse_n_races, horse_win_rate, horse_place_rate, horse_avg_finish, horse_finish_1/2/3, horse_days_since_last | 累積・直近成績 |
| フォーム | horse_recent_form, horse_form_trend | 直近3走の加重平均着順・上昇/下降トレンド |
| 馬の条件別成績 | horse_place_rate_surface/dist/venue | 同一馬場・距離帯・競馬場での複勝率 |
| スピード | horse_avg_speed_index, horse_avg_last3f | 偏差値化スピード指数、上がり3F平均 |
| 騎手 | jockey_n_rides, jockey_win_rate, jockey_place_rate, jockey_place_rate_surface/dist | 直近100走成績・条件別 |
| 調教師 | trainer_n_rides, trainer_win_rate, trainer_place_rate, trainer_place_rate_surface/dist | 直近100走成績・条件別 |
| コンビ | combo_n_rides, combo_place_rate | 騎手×馬の組み合わせ成績 |

### 3. モデル

- **アルゴリズム**: LightGBM 二値分類
- **ターゲット**: `is_top3`（3着以内）または `is_win`（1着）
- **時系列分割**: 日付で train / val / test を分割（ランダム分割禁止）
- **評価指標**: AUC, hit_rate@3, precision@3

---

## API 仕様

### GET /api/races/
レース一覧を返す（最大50件）

**クエリパラメータ:**
- `date`: `YYYY-MM-DD`（任意）

### GET /api/races/{race_id}
レース詳細と出走馬情報を返す

### POST /api/predictions/?race_id={race_id}
指定レースの予測を実行して返す

**レスポンス:**
```json
{
  "race_id": "202405021211",
  "model_version": "lgbm_is_top3",
  "predictions": [
    {
      "horse_id": "2021105143",
      "name": "ダノンデサイル",
      "predicted_rank": 1,
      "place_prob": 0.412,
      "win_prob": 0.183
    }
  ]
}
```

---

## 開発ロードマップ

### フェーズ1: 基盤構築 ✅ 完了
- [x] netkeiba スクレイパー（EUC-JP 対応、rate limiting）
- [x] SQLite ストレージ（WAL モード、自動マイグレーション）
- [x] 特徴量エンジニアリング（41特徴量、データ漏洩防止）
- [x] LightGBM 学習パイプライン（時系列分割）
- [x] FastAPI 予測・レース API
- [x] React フロントエンド（予測テーブル、確率バー表示）

### フェーズ2: 精度向上 🔄 次のステップ
- [ ] データ収集: 2年分以上の JRA レース結果を収集
- [ ] モデル再学習: train AUC と val AUC のギャップを 0.05 以内に
- [ ] 特徴量追加: コーナー通過順位の変化（追い込み/逃げ馬判定）
- [ ] レース前情報: オッズ（直前）の自動取得

### フェーズ3: UX 改善 📋 将来
- [ ] 開催日カレンダーからレース選択
- [ ] 予測結果の的中履歴ダッシュボード
- [ ] 馬券購入金額シミュレーション（期待値計算）
- [ ] LINE / メール 通知（レース前の自動予測送信）

---

## 運用フロー

```
毎週金曜夜:
  python scripts/collect_data.py --start <前週月曜> --end <今日>

毎週土曜朝（開催前）:
  python scripts/train_model.py         # モデル再学習
  uvicorn app.main:app --reload          # API 起動
  npm run dev                            # UI 起動

レース後:
  python scripts/collect_data.py --date <今日>  # 結果を追加収集
```

---

## 技術スタック

| 層 | 技術 | バージョン |
|---|---|---|
| 言語 | Python | 3.14 |
| Web フレームワーク | FastAPI | 0.115 |
| ML | LightGBM | 4.5 |
| データ処理 | pandas / numpy | 2.2 / 2.1 |
| データベース | SQLite (WAL モード) | 内蔵 |
| フロントエンド | React + Vite | 18 / 5 |
| HTTP クライアント | axios | 1.7 |

---

## 制約・注意事項

- **スクレイピング**: netkeiba 利用規約の範囲内で使用。2秒/リクエストのインターバルを厳守。
- **予測の限界**: 馬の体調・パドック評価・当日オッズ変動は考慮しない。あくまで参考情報として利用すること。
- **データ品質**: 地方競馬（NAR）のデータも混在するが、モデルは JRA レースの予測に特化している。
