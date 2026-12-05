# 資料庫設計文件（DB_SCHEMA）— 監造計畫書生成模組

本模組採 SQLAlchemy 2.x ORM 建模，兼容本機開發用 **SQLite** 與正式環境 **PostgreSQL**（金額與數量一律採 `NUMERIC` 映射 Python `Decimal`；JSON 結構採 `JSON` 欄位，PostgreSQL 可升級為 `JSONB`）。

---

## 一、既有系統對接資料表（外部依賴／獨立開發時提供相容定義）

| 資料表 | 核心欄位 | 與本模組之關聯 |
| :--- | :--- | :--- |
| `contract_versions` | `id`, `project_id`, `version_no`, `contract_no`, `project_name`, `budget_amount (NUMERIC(18,0))`, `created_at` | 提供標案預算金額與契約版本基準 |
| `boq_items` | `id`, `contract_version_id`, `item_no`, `pcces_code`, `description`, `unit`, `quantity (NUMERIC(18,4))`, `unit_price (NUMERIC(18,0))`, `amount (NUMERIC(18,0))`, `is_major_item` | PCCES `.xml` 一般工項來源，驅動工項比對與表 1.1 |
| `supervision_plans` | `id`, `project_id`, `plan_draft_id`, `version_no`, `approved_by`, `approved_at`, `docx_path`, `odt_path`, `pdf_path` | M6 核定回寫目標：正式核定計畫書主檔 |
| `inspection_hold_points` | `id`, `project_id`, `supervision_plan_id`, `work_item_name`, `phase`, `check_item`, `standard_quantitative`, `check_timing` | M6 核定回寫目標：檢驗停留點清單 |
| `inspection_checklist_templates` | `id`, `project_id`, `supervision_plan_id`, `work_item_name`, `items_json`, `version_no` | M6 核定回寫目標：現場施工抽查紀錄範本（表 7.3 數位化） |
| `plan_submission_registers` | `id`, `project_id`, `supervision_plan_id`, `plan_category`, `plan_name`, `due_timing`, `review_basis`, `status` | M6 三大管制總表之一：計畫書送審管制總表 |
| `material_submission_registers` | `id`, `project_id`, `supervision_plan_id`, `pcces_code_prefix`, `material_name`, `spec_standard`, `need_sampling`, `need_factory_inspect`, `required_docs_json`, `status` | M6 三大管制總表之二：材料送審管制總表（表 5.1） |
| `inspection_test_registers` | `id`, `project_id`, `supervision_plan_id`, `register_type`, `pcces_code_prefix`, `item_name`, `test_timing`, `test_frequency`, `standard_summary`, `status` | M6 三大管制總表之三：抽檢試驗管制總表（表 5.2＋表 6.1） |

---

## 二、本模組新增六張核心資料表

### 1. `plan_gen_configs`（監造計畫書生成設定檔）

儲存四維法規開關、擴充章節旗標與第 1 章工程概要 8 大欄位。

| 欄位名稱 | 型別 | 約束 | 說明 |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | PK, Auto | 主鍵 |
| `project_id` | `Integer` | Not Null, Index | 所屬工程專案 ID |
| `contract_version_id` | `Integer` | FK -> `contract_versions.id`, Nullable | 對應契約版本 ID |
| `budget_amount` | `Numeric(18, 0)` | Not Null | 工程預算金額（新台幣元整，`Decimal`） |
| `budget_tier` | `String(32)` | Not Null | `over_50m` / `between_10m_and_50m` / `between_1_5m_and_10m` |
| `project_type` | `String(32)` | Not Null | `public_building`（公有建築物）/ `general_public_works`（一般公共工程） |
| `has_pcm` | `Boolean` | Not Null, Default `False` | 是否委託專案管理廠商（PCM） |
| `has_mep_equipment` | `Boolean` | Not Null, Default `False` | 是否含運轉類機電設備（驅動第 6 章與表 3.1 第 5-5 條） |
| `include_audit_chapter` | `Boolean` | Nullable | 中級距（1,000萬～未達5,000萬）是否選配第 8 章品質稽核 |
| `include_ext_chapters` | `JSON` | Not Null, Default `{}` | 擴充章節旗標，如 `{"ch10_osh_env": true, "ch11_flood_prevention": true}` |
| `overview_json` | `JSON` | Not Null, Default `{}` | 第 1 章工程概要 8 大欄位（工程名稱、主辦機關、工程地點、契約金額、工期、設計單位、監造單位、承攬廠商、工址環境與規模說明等） |
| `created_at` / `updated_at` | `DateTime` | Not Null | 建立／更新時間（UTC） |

---

### 2. `std_material_specs`（材料設備標準知識庫 — 表 5.1 / 表 5.2）

| 欄位名稱 | 型別 | 約束 | 說明 |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | PK, Auto | 主鍵 |
| `pcces_code_prefix` | `String(32)` | Not Null, Index | PCCES 綱要編碼前綴（如 `03310`, `03210`, `16401`） |
| `material_name` | `String(128)` | Not Null | 材料／設備標準名稱 |
| `category` | `String(32)` | Not Null | 分類：`architecture`（建築）/ `civil`（土木）/ `mep`（水電／機電） |
| `keywords_json` | `JSON` | Not Null, Default `[]` | 關鍵字比對清單 |
| `spec_standard` | `String(255)` | Not Null | 規範／CNS 標準（如 `CNS 3090 預拌混凝土`） |
| `need_sampling` | `Boolean` | Not Null, Default `True` | 是否需取樣試驗 |
| `need_factory_inspect` | `Boolean` | Not Null, Default `False` | 是否需辦理廠驗 |
| `sampling_timing` | `String(128)` | Not Null | 檢試驗時機（如 `進場澆置前`） |
| `sampling_frequency` | `String(128)` | Not Null | 規定抽（取）樣頻率（如 `每 100 m³ 取樣 1 組（3 顆）`） |
| `required_docs_json` | `JSON` | Not Null, Default `[]` | 送審應附文件清單（出廠證明、TAF 試驗報告、型錄、樣品等） |

---

### 3. `std_construction_specs`（施工抽查標準單一資料源 — 同源渲染表 7.2 與表 7.3）

| 欄位名稱 | 型別 | 約束 | 說明 |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | PK, Auto | 主鍵 |
| `pcces_code_prefix` | `String(32)` | Not Null, Index | PCCES 綱要編碼前綴 |
| `work_item_name` | `String(128)` | Not Null, Index | 分項工程名稱（如 `鋼筋工程`、`混凝土工程`） |
| `category` | `String(32)` | Not Null | 分類：`architecture` / `civil` / `mep` |
| `keywords_json` | `JSON` | Not Null, Default `[]` | 關鍵字比對清單 |
| `is_concealed_or_critical` | `Boolean` | Not Null, Default `False` | 是否為隱蔽部分或重要結構工項（QA 檢查必含停留點） |
| `phase` | `String(16)` | Not Null | 施工階段：`施工前` / `施工中` / `施工後` |
| `sub_stage` | `String(64)` | Not Null | 子階段／作業步驟（如 `材料進場`、`綁紮組裝`、`養護拆模`） |
| `check_item` | `String(128)` | Not Null | 具體管理項目 |
| `standard_quantitative` | `String(255)` | Not Null | 量化管理標準（須含數值、單位或規範條文） |
| `tolerance` | `String(128)` | Not Null | 容許誤差（如 `±10mm`、`+0/-5mm`、`不得小於設計值`） |
| `check_timing` | `String(128)` | Not Null | 抽查時機（施工節點，不可寫頻率） |
| `is_hold_point` | `Boolean` | Not Null, Default `False` | 是否為檢驗停留點（渲染加註 `＊` 號並連動表 7.1） |
| `check_method` | `String(128)` | Not Null | 抽查方法（量具／儀器／試驗方法） |
| `check_frequency` | `String(128)` | Not Null | 抽查頻率（須為量化比率或次數，不可與時機混淆） |
| `nonconformity_action` | `String(255)` | Not Null | 具體不符合之處置方式（禁止僅寫依規定辦理／修正） |
| `record_doc` | `String(128)` | Not Null | 管理紀錄與佐證文件（表單＋照片／報告） |

---

### 4. `std_mep_test_specs`（運轉類機電三階段測試知識庫 — 表 6.1）

| 欄位名稱 | 型別 | 約束 | 說明 |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | PK, Auto | 主鍵 |
| `pcces_code_prefix` | `String(32)` | Not Null, Index | PCCES 編碼前綴（如 `16231` 發電機、`15140` 泵浦） |
| `equipment_category` | `String(128)` | Not Null, Index | 設備分類（電力配電盤、緊急發電機、空調冰水主機、消防泵浦、給排水泵浦、電梯、污水處理設備、弱電監控等） |
| `keywords_json` | `JSON` | Not Null, Default `[]` | 關鍵字比對清單 |
| `test_stage` | `String(32)` | Not Null | `單機測試` / `系統運轉測試` / `整體功能試運轉` |
| `check_item` | `String(128)` | Not Null | 測試管理項目 |
| `standard_quantitative` | `String(255)` | Not Null | 量化測試標準（含容許誤差） |
| `check_timing` | `String(128)` | Not Null | 抽驗時機 |
| `check_method` | `String(128)` | Not Null | 抽驗方法與儀器 |
| `check_frequency` | `String(128)` | Not Null | 抽驗頻率 |
| `nonconformity_action` | `String(255)` | Not Null | 具體不合格處置 |
| `record_doc` | `String(128)` | Not Null | 測試紀錄表單與佐證 |
| `required_report_codes_json` | `JSON` | Not Null, Default `[]` | 對應 A–E 必交測試報告代碼（A 完整測試紀錄、B 性能曲線、C 校正報告、D 操作維護手冊、E 教育訓練紀錄） |

---

### 5. `plan_drafts`（監造計畫書版次與快照表）

| 欄位名稱 | 型別 | 約束 | 說明 |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | PK, Auto | 主鍵 |
| `project_id` | `Integer` | Not Null, Index | 所屬專案 ID |
| `config_id` | `Integer` | FK -> `plan_gen_configs.id`, Not Null | 關聯設定檔 ID |
| `version_no` | `Integer` | Not Null, Default `1` | 提報版次（1, 2, 3...） |
| `status` | `String(32)` | Not Null, Default `草稿` | `草稿` / `送審中` / `修訂中` / `已核定` |
| `snapshot_json` | `JSON` | Not Null, Default `{}` | 該版次完整結構化計畫書資料快照（含規則結果與選定標準） |
| `review_comments_json` | `JSON` | Not Null, Default `[]` | 審查意見回覆對照表（對應實務表 0.3） |
| `docx_path` | `String(512)` | Nullable | `.docx` 產出檔路徑 |
| `odt_path` | `String(512)` | Nullable | `.odt` 產出檔路徑 |
| `pdf_path` | `String(512)` | Nullable | `.pdf` 產出檔路徑 |
| `created_by` | `String(64)` | Nullable | 建立人員帳號 |
| `approved_by` | `String(64)` | Nullable | 核定人員帳號 |
| `approved_at` | `DateTime` | Nullable | 核定時間 |
| `created_at` / `updated_at` | `DateTime` | Not Null | 建立／更新時間 |

---

### 6. `plan_qa_reports`（自動化防呆檢核報告表）

| 欄位名稱 | 型別 | 約束 | 說明 |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | PK, Auto | 主鍵 |
| `plan_draft_id` | `Integer` | FK -> `plan_drafts.id`, Not Null, Index | 關聯計畫書草稿 ID |
| `error_count` | `Integer` | Not Null, Default `0` | 阻擋定版之 Error 總數 |
| `warning_count` | `Integer` | Not Null, Default `0` | 提醒確認之 Warning 總數 |
| `findings_json` | `JSON` | Not Null, Default `[]` | 檢核明細陣列（含 `rule_code`, `severity`, `chapter`, `field_path`, `message`, `suggestion`） |
| `checked_at` | `DateTime` | Not Null | 檢核執行時間（UTC） |
