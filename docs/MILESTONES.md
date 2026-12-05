# 開發里程碑與驗收標準（MILESTONES）

## 總覽進度

| 里程碑 | 名稱 | 狀態 | 目標摘要 |
| :--- | :--- | :---: | :--- |
| **M1** | 資料模型、四維規則引擎、工項比對與種子標準庫 | 已完成（43/43 通過） | 6 張增量表、ORM/Schema、24 組合規則引擎、`boq_matcher.py`、32 組高頻工項種子與 Pytest 驗收 |
| **M2** | 直橫混排文件引擎與三格式匯出 | 已完成（47/47 通過） | `doc_renderer.py`、`exporter.py`、直橫分節母版、表 3.1–11.7 樣板與 300 DPI 圖表繪製 |
| **M3** | QA 防呆檢核器 | 已完成（54/54 通過） | `qa_validator.py`（跨章一致性、職稱禁令、第 7 章五大禁忌、停留點檢查、他案殘留掃描） |
| **M4** | LLM 受約束補全 | 已完成（60/60 通過） | `llm_assistant.py`（第 1 章環境潤飾與特殊工項抽查標準草擬，強制 Pydantic 與五大禁忌驗證） |
| **M5** | 前端 5 步驟精靈與預覽介面 | 已完成（Build＋60/60 通過） | React + Vite + Tailwind 精靈、即時防呆紅黃燈面板、審查意見版次對照與下載 |
| **M6** | 核定定版與回寫三大管制總表 | 已完成（64/64 通過＋前端 Build） | `sync_service.py`、RBAC 權限鎖定、QA 阻擋閘門、一鍵回寫 `supervision_plans` 與三大管制總表 |

---

## 各里程碑詳細驗收條件（Definition of Done）

### M1：資料模型與規則引擎
- **交付項目**：
  - `backend/app/core/database.py`、`backend/app/core/security.py`
  - `backend/app/modules/plan_generator/models.py`（6 張增量表＋對接表）
  - `backend/app/modules/plan_generator/schemas.py`（Pydantic v2 完整契約）
  - `backend/app/modules/plan_generator/rule_engine.py`（四維規則引擎＋擴充章節＋表 4.1 星號過濾＋表 3.1 機電開關）
  - `backend/app/modules/plan_generator/boq_matcher.py`（PCCES 編碼前綴＋關鍵字雙重比對＋機電設備自動偵測）
  - `backend/app/modules/plan_generator/templates/seed_standards.json`（30+ 組涵蓋建築／土木／水電／機電之高頻工項標準庫，零違反五大禁忌）
  - `backend/app/modules/plan_generator/seed_loader.py` 與 `router.py`（M1 設定／規則預覽／比對／標準庫 API）
  - Alembic 初始遷移設定或 SQLAlchemy schema 驗證腳本
- **驗收條件**：
  - Pytest 通過 **3 級預算 × 2 種工程屬性 × 2 種 PCM 狀態 × 2 種機電狀態 = 24 種完整組合**測試。
  - 精確驗證邊界金額（1,499,999 / 1,500,000 / 9,999,999 / 10,000,000 / 49,999,999 / 50,000,000 `Decimal`）。
  - 驗證表 4.1 在 `< 5,000 萬` 時 100% 過濾所有 `＊` 號項目，在 `>= 5,000 萬` 時完整保留。
  - 驗證表 3.1 第 5-5 條與第 6 章隨 `has_mep_equipment` 同步開關。
  - 驗證 30+ 組高頻工項種子資料全數滿足量化標準、非混淆頻率、具體不合格處置與隱蔽工項停留點要求。

### M2：直橫混排文件引擎
- **交付項目**：`doc_renderer.py`、`exporter.py`、`templates/master_plan.docx`、`templates/partials/`、圖表繪製器。
- **驗收條件**：一次產出 `.docx`、`.odt`、`.pdf` 三格式無跑版；表 5.1/5.2/6.1/7.2 自動橫向且跨頁重複表頭；表 7.2 與表 7.3 數據 100% 同源一致。

### M3：QA 防呆檢核器
- **交付項目**：`qa_validator.py` 與 QA 檢核 API。
- **驗收條件**：刻意注入五大類錯誤（人名出現在職掌、缺量化標準、時機與頻率混淆、模糊不合格處置、缺停留點、他案殘留）時 100% 攔截為 Error 並回傳精準章節欄位定位。

### M4：LLM 受約束補全
- **交付項目**：`llm_assistant.py` 與對應 API。
- **驗收條件**：所有 AI 回傳皆經 Pydantic Schema 與五大禁忌驗證，不合規自動重試或降級退回人工填寫，絕不修改固定條文或 Word XML。

### M5：前端精靈與預覽介面
- **交付項目**：React + Vite + Tailwind 前端 5 步驟精靈、QA 紅黃燈面板、審查意見對照與下載介面。
- **驗收條件**：監造人員可在瀏覽器完成從設定到下載三格式之端對端流程。

### M6：核定回寫三大總表
- **交付項目**：`sync_service.py`、RBAC 權限檢核整合。
- **驗收條件**：僅監造主管或業主（且 QA Error 為 0）可核定定版；核定後自動寫入 `supervision_plans`、`inspection_hold_points`、`inspection_checklist_templates`。
