# 競馬予測アプリ

機械学習を用いて競馬レースの着順（1着・3着以内）を予測するWebアプリ。

## 技術スタック

| 層 | 技術 |
|---|---|
| バックエンド | Python / FastAPI |
| 機械学習 | LightGBM / XGBoost / scikit-learn |
| フロントエンド | React (Vite) |

## プロジェクト構成

```
keiba-prediction/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI エントリーポイント
│   │   ├── api/             # エンドポイント (races, predictions)
│   │   ├── models/          # ML モデルラッパー
│   │   └── data/            # 特徴量エンジニアリング
│   ├── requirements.txt
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── pages/           # RaceList, RaceDetail
│   │   └── components/
│   └── package.json
├── data/
│   ├── raw/                 # 収集した生データ
│   └── processed/           # 前処理済みデータ
└── notebooks/               # 分析・実験用 Jupyter Notebook
```

## セットアップ

### バックエンド

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### フロントエンド

```bash
cd frontend
npm install
npm run dev
```

API: http://localhost:8000  
UI:  http://localhost:5173

## 開発ロードマップ

- [ ] データ収集スクレイパーの実装
- [ ] 特徴量エンジニアリング
- [ ] LightGBM ランキングモデルの学習
- [ ] 予測APIの実装
- [ ] フロントエンドUI の充実
