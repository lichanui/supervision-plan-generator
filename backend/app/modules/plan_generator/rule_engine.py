"""Four-dimensional regulatory rule engine for Public Works Supervision Plans.

Implements PCC 《監造計畫製作綱要（101.12 版 ODF）》 and 《公共工程施工品質管理作業要點》第 8 點:
1. Budget tier (Decimal NTD): >= 50M / 10M..<50M / 1.5M..<10M
2. Project type × PCM flag: 4-choose-1 《施工階段契約約定權責分工表》
3. Operational MEP equipment flag: toggles Chapter 6 (Table 6.1) & Table 3.1 item 5-5
4. Table 4.1 asterisk (*) filtering when budget < 50,000,000
5. Practical extended chapters toggle: Ch. 10 (OSH & Env) & Ch. 11 (Flood Prevention)
"""

from __future__ import annotations

from decimal import Decimal

from app.modules.plan_generator.schemas import (
    BudgetTier,
    ChapterSpec,
    PageOrientation,
    ProjectType,
    ResponsibilityMatrixInfo,
    RuleEngineInput,
    RuleEvaluationResult,
    Table31Item,
    Table41Item,
)

# Exact Decimal thresholds in NTD (never float)
THRESHOLD_AUDIT = Decimal("50000000")  # 查核金額：5,000 萬元
THRESHOLD_MEDIUM = Decimal("10000000")  # 1,000 萬元
THRESHOLD_PUBLIC_NOTICE = Decimal("1500000")  # 公告金額：150 萬元

BUDGET_TIER_LABELS: dict[BudgetTier, str] = {
    BudgetTier.OVER_50M: "查核金額以上（5,000萬元以上）",
    BudgetTier.BETWEEN_10M_AND_50M: "1,000萬元以上未達5,000萬元",
    BudgetTier.BETWEEN_1_5M_AND_10M: "公告金額150萬元以上未達1,000萬元（精簡架構）",
}


def classify_budget_tier(budget_amount: Decimal) -> BudgetTier:
    """Classify project budget amount strictly using Decimal comparisons."""
    amount = Decimal(str(budget_amount))
    if amount >= THRESHOLD_AUDIT:
        return BudgetTier.OVER_50M
    if amount >= THRESHOLD_MEDIUM:
        return BudgetTier.BETWEEN_10M_AND_50M
    return BudgetTier.BETWEEN_1_5M_AND_10M


def select_responsibility_matrix(
    project_type: ProjectType, has_pcm: bool
) -> ResponsibilityMatrixInfo:
    """4-choose-1 PCC 《施工階段契約約定權責分工表》 selector."""
    matrix_map: dict[tuple[ProjectType, bool], ResponsibilityMatrixInfo] = {
        (ProjectType.PUBLIC_BUILDING, True): ResponsibilityMatrixInfo(
            code="public_building_with_pcm",
            title="公有建築物施工階段契約約定權責分工表（有委託專案管理廠商）",
            project_type=ProjectType.PUBLIC_BUILDING,
            has_pcm=True,
            parties=["主辦機關", "專案管理廠商（PCM）", "監造單位", "承攬廠商"],
            template_key="responsibility_public_building_pcm",
        ),
        (ProjectType.PUBLIC_BUILDING, False): ResponsibilityMatrixInfo(
            code="public_building_without_pcm",
            title="公有建築物施工階段契約約定權責分工表（無委託專案管理廠商）",
            project_type=ProjectType.PUBLIC_BUILDING,
            has_pcm=False,
            parties=["主辦機關", "監造單位", "承攬廠商"],
            template_key="responsibility_public_building_no_pcm",
        ),
        (ProjectType.GENERAL_PUBLIC_WORKS, True): ResponsibilityMatrixInfo(
            code="general_public_works_with_pcm",
            title="公共工程施工階段契約約定權責分工表（有委託專案管理廠商）",
            project_type=ProjectType.GENERAL_PUBLIC_WORKS,
            has_pcm=True,
            parties=["主辦機關", "專案管理廠商（PCM）", "監造單位", "承攬廠商"],
            template_key="responsibility_general_works_pcm",
        ),
        (ProjectType.GENERAL_PUBLIC_WORKS, False): ResponsibilityMatrixInfo(
            code="general_public_works_without_pcm",
            title="公共工程施工階段契約約定權責分工表（無委託專案管理廠商）",
            project_type=ProjectType.GENERAL_PUBLIC_WORKS,
            has_pcm=False,
            parties=["主辦機關", "監造單位", "承攬廠商"],
            template_key="responsibility_general_works_no_pcm",
        ),
    }
    return matrix_map[(project_type, has_pcm)]


def build_table_3_1_items(has_mep_equipment: bool) -> list[Table31Item]:
    """Build Table 3.1 (品質計畫審查重點表 — 10 core items + conditional item 5-5 MEP testing)."""
    base_items: list[Table31Item] = [
        Table31Item(
            item_code="1",
            chapter_title="計畫概要",
            review_points=[
                "是否完整涵蓋工程名稱、主辦機關、設計監造單位、承攬廠商、地點、工期、預算及主要施工項目。",
                "是否就適用對象及契約特定名詞定義清楚說明，以避免認知差異。",
            ],
        ),
        Table31Item(
            item_code="2",
            chapter_title="管理責任與品管組織",
            review_points=[
                "施工與品管組織架構是否建立完整，且品管人員人數與資格符合契約及品管要點規定。",
                "品管組織是否明訂專責職掌，且品管人員受過合格品管訓練並依規定登錄。",
            ],
        ),
        Table31Item(
            item_code="3",
            chapter_title="施工要領",
            review_points=[
                "是否依主要施工項目分別編訂施工要領（含機具、材料、施工步驟、流程圖與檢驗停留點）。",
                "是否將契約圖說、施工規範及職安衛注意要點完整納入。",
            ],
        ),
        Table31Item(
            item_code="4",
            chapter_title="品質管理標準",
            review_points=[
                "是否涵蓋管理項目、量化管理標準（含容許誤差）、檢查時機、方法、頻率與不符合處置。",
                "是否明確標註檢驗停留點並與自主檢查表一致對應。",
            ],
        ),
        Table31Item(
            item_code="5",
            chapter_title="材料及施工檢驗程序",
            review_points=[
                "是否訂定材料樣品送審、進場檢試驗、施工檢驗及工地物料區隔管理程序。",
                "是否訂定不合格材料與施工之退料／矯正處置流程及試驗單位資格（TAF認證）。",
            ],
        ),
        Table31Item(
            item_code="5-5",
            chapter_title="設備功能運轉檢測程序及標準（運轉類機電設備專用）",
            review_points=[
                "是否繪製機電系統架構圖，釐清零組件、次系統與整體系統間之關聯性。",
                "是否規劃單機設備測試、系統運轉測試及整體功能試運轉三階段計畫，並明列 A–E 必交測試報告。",
            ],
            is_mep_conditional=True,
            enabled=has_mep_equipment,
        ),
        Table31Item(
            item_code="6",
            chapter_title="自主檢查表",
            review_points=[
                "是否針對各施工項目訂定自主檢查表，且檢查標準與品質管理標準完全一致。",
                "表單是否具備檢查位置、時機、量化實測值、不合格複查追蹤及現場工程師／工地主任簽認欄位。",
            ],
        ),
        Table31Item(
            item_code="7",
            chapter_title="不合格品之管制",
            review_points=[
                "是否明訂現場檢驗與抽試驗不合格之區隔儲存標示、退料與追蹤改善管制表格。",
                "是否針對高頻率缺失或重大不合格訂定專案管制機制。",
            ],
        ),
        Table31Item(
            item_code="8",
            chapter_title="矯正與預防措施",
            review_points=[
                "是否明訂矯正與預防措施之啟動時機、原因分析、執行流程、結果紀錄與成效評估方法。",
            ],
        ),
        Table31Item(
            item_code="9",
            chapter_title="內部品質稽核",
            review_points=[
                "是否敘明品管人員執行內部品質稽核之權責、稽核頻率、時程計畫及稽核7步驟流程與表單。",
            ],
        ),
        Table31Item(
            item_code="10",
            chapter_title="文件紀錄管理系統",
            review_points=[
                "是否訂定文件與品質紀錄分類編碼原則、收發文流程、專人保管、失效防誤用及移交清單。",
            ],
        ),
    ]
    return [item for item in base_items if item.enabled]


# Complete 13-category Table 4.1 (整體施工計畫審查重點表) per PCC 101.12 & real-world approved reference.
_TABLE_4_1_MASTER: list[tuple[str, str, str, str, bool]] = [
    ("一", "工程概述", "1-1", "列出工程主要施工項目、材料規格、工法並概估數量。", False),
    ("一", "工程概述", "1-2", "契約特定專有名詞與語義是否適當定義清楚。", False),
    ("二", "開工前置作業", "2-1", "依設計圖說之地質調查或土壤分析資料進行詳細研判與複勘。", False),
    ("二", "開工前置作業", "2-2", "對工址內地上用地、障礙物與既有設施提出調查及處置說明。", False),
    ("二", "開工前置作業", "2-3", "對工址內地下管線、障礙物數量、位置及深度提出調查與保護方式。", False),
    ("二", "開工前置作業", "2-4", "＊蒐集工址附近歷年氣溫、降雨、颱風及河川流域水文資料供計畫參考。", True),
    ("二", "開工前置作業", "2-5", "＊對可能受開挖或施工影響之鄰房提出現況鑑定檢查做法。", True),
    ("三", "施工作業管理", "3-1", "工地組織是否包含必要人員並明訂責任職掌。", False),
    ("三", "施工作業管理", "3-2", "＊分別對勞動力市場及主要物料供應市場進行調查評估。", True),
    ("三", "施工作業管理", "3-3", "檢討主要施工機具與設備需求數量並提出合理推估依據。", False),
    ("三", "施工作業管理", "3-4", "配合工址特性詳實規劃整體施工順序，並納入臨時道路及附屬設施。", False),
    ("三", "施工作業管理", "3-5", "納入主辦機關行政規定、協調會議規劃及各項書圖審查流程。", False),
    ("四", "進度管理", "4-1", "施工預定進度表（網圖／桿狀圖）是否標示要徑項目及計算基準。", False),
    ("四", "進度管理", "4-2", "施工前協調會議結論是否納入進度與介面管理。", False),
    ("四", "進度管理", "4-3", "明訂各項進度檢討與界面協調會議召開時機及原則。", False),
    ("四", "進度管理", "4-4", "說明進度落後預警門檻、異常分析與趕工處置方式。", False),
    ("五", "假設工程計畫", "5-1", "工區配置考量車輛動線、材料運輸、加工區、堆置區與臨時廠房。", False),
    ("五", "假設工程計畫", "5-2", "整地計畫與工區配置相符，並說明舊有建物與障礙物清除方式。", False),
    ("五", "假設工程計畫", "5-3", "＊規劃臨時房舍、臨時用地、臨時道路及便橋之設置與復原。", True),
    ("五", "假設工程計畫", "5-4", "＊合理預估及計算施工臨時用電容量與安全配置。", True),
    ("五", "假設工程計畫", "5-5", "＊規劃臨時給排水設施（飲水、盥洗、工程用水及污水處理排放）。", True),
    ("六", "施工測量", "6-1", "提出控制測量方法、基準點引測及相關參考精度。", False),
    ("六", "施工測量", "6-2", "提出施工測量與放樣方法、檢核頻率及項目。", False),
    ("六", "施工測量", "6-3", "＊依設計圖說提出原地面收方測量方式與計價依據。", True),
    ("七", "施工區域排水系統", "7-1", "＊調查工址現有灌排水系統關聯性並規劃臨時排水系統。", True),
    ("七", "施工區域排水系統", "7-2", "＊規劃施工中擋水、截水及抽排水措施。", True),
    ("七", "施工區域排水系統", "7-3", "＊如涉河川橋梁或堤防，依需求提出防洪方式、破堤計畫及應變措施。", True),
    ("八", "分項工程施工計畫", "8-1", "依契約及工程特性擬訂分項工程施工計畫清單（未達1,000萬併入整體檢討）。", False),
    ("八", "分項工程施工計畫", "8-2", "說明各分項工程施工計畫間之施工順序與界面關聯。", False),
    ("八", "分項工程施工計畫", "8-3", "擬訂分項工程施工計畫提送審查時程管制表。", False),
    ("九", "職業安全衛生管理計畫", "9-1", "訂定職安衛組織架構圖及各單位人員安全衛生職掌。", False),
    ("九", "職業安全衛生管理計畫", "9-2", "提出協議組織運作方式、危害告知及承攬管理機制。", False),
    ("九", "職業安全衛生管理計畫", "9-3", "訂定職安衛教育訓練類別、對象、人數與實施計畫。", False),
    ("九", "職業安全衛生管理計畫", "9-4", "訂定自動檢查程序、檢查表格及執行結果覆核機制。", False),
    ("九", "職業安全衛生管理計畫", "9-5", "檢討職安衛設施細項並對應契約安全衛生經費。", False),
    ("十", "緊急應變及防災計畫", "10-1", "建構完整緊急應變編組與各類災害處理標準作業程序。", False),
    ("十", "緊急應變及防災計畫", "10-2", "建立緊急應變連絡網、醫療救援與機關通報流程。", False),
    ("十", "緊急應變及防災計畫", "10-3", "考量汛期颱風豪雨影響，擬訂防汛整備、演練與自主抽查紀錄表。", False),
    ("十", "緊急應變及防災計畫", "10-4", "＊針對施工潛在重大災害進行風險評估與防救演習計畫。", True),
    ("十一", "環境保護執行計畫", "11-1", "＊訂定環保管理組織與專責人員工作職掌。", True),
    ("十一", "環境保護執行計畫", "11-2", "＊依噪音管制標準訂定低噪音工法與噪音減輕對策。", True),
    ("十一", "環境保護執行計畫", "11-3", "＊依振動控制標準訂定降低振動施工方法與對策。", True),
    ("十一", "環境保護執行計畫", "11-4", "＊依水污染防治標準訂定裸露地表、逕流、洗車與作業廢水處理對策。", True),
    ("十一", "環境保護執行計畫", "11-5", "＊依廢棄物清理法訂定營建剩餘土石方、泥漿與一般廢棄物清運對策。", True),
    ("十一", "環境保護執行計畫", "11-6", "＊依空氣污染防制標準訂定防塵網、灑水、洗車台及廢氣減量對策。", True),
    ("十一", "環境保護執行計畫", "11-7", "＊提出對工址周邊陸域及水域動植物生態影響減輕措施。", True),
    ("十二", "施工交通維持及安全管制措施", "12-1", "＊歸納工程相關道路交通與安全管制法令規章。", True),
    ("十二", "施工交通維持及安全管制措施", "12-2", "充分說明交通維持與安全管制措施並附必要交維圖說。", False),
    ("十二", "施工交通維持及安全管制措施", "12-3", "檢討運輸路線限制條件、容許車型、時段管制及警示配置。", False),
    ("十三", "移交管理計畫", "13-1", "明確條列竣工後擬移交主辦機關之竣工圖說與文件紀錄清單。", False),
    ("十三", "移交管理計畫", "13-2", "規劃設備操作維護教育訓練計畫項目、時數與辦理時程。", False),
]


def build_table_4_1_items(
    budget_tier: BudgetTier,
) -> tuple[list[Table41Item], list[Table41Item]]:
    """Return (included_items, filtered_out_items) for Table 4.1.

    When budget < 50,000,000 (not OVER_50M), all asterisk (*) items are filtered out.
    """
    filter_asterisks = budget_tier != BudgetTier.OVER_50M
    included: list[Table41Item] = []
    filtered_out: list[Table41Item] = []

    for cat_no, cat_title, item_no, desc, is_ast in _TABLE_4_1_MASTER:
        should_include = not (filter_asterisks and is_ast)
        item = Table41Item(
            category_no=cat_no,
            category_title=cat_title,
            item_no=item_no,
            description=desc,
            is_asterisk=is_ast,
            included=should_include,
        )
        if should_include:
            included.append(item)
        else:
            filtered_out.append(item)
    return included, filtered_out


def evaluate_plan_rules(rule_input: RuleEngineInput) -> RuleEvaluationResult:
    """Evaluate all 4 regulatory dimensions + extended chapters deterministically."""
    warnings: list[str] = []
    budget = rule_input.budget_amount
    budget_tier = classify_budget_tier(budget)

    if budget < THRESHOLD_PUBLIC_NOTICE:
        warnings.append(
            f"工程預算 {budget:,} 元未達公告金額（1,500,000 元），系統比照 150 萬～未達 1,000 萬元精簡架構生成。"
        )

    # Dimension 2: Project Type x PCM -> 4-choose-1 responsibility matrix
    responsibility_matrix = select_responsibility_matrix(
        project_type=rule_input.project_type,
        has_pcm=rule_input.has_pcm,
    )

    # Dimension 1 + 3: Chapter enablement
    is_streamlined = budget_tier == BudgetTier.BETWEEN_1_5M_AND_10M
    enable_ch2 = not is_streamlined
    enable_ch6 = rule_input.has_mep_equipment
    enable_ch9 = not is_streamlined

    if budget_tier == BudgetTier.OVER_50M:
        enable_ch8 = True
    elif budget_tier == BudgetTier.BETWEEN_10M_AND_50M:
        enable_ch8 = bool(rule_input.include_audit_chapter)
    else:
        enable_ch8 = False
        if rule_input.include_audit_chapter:
            warnings.append("工程未達 1,000 萬元採精簡架構，已自動省略第 8 章品質稽核。")

    merge_sub_construction_plan = is_streamlined
    include_table_4_2 = not is_streamlined
    filter_table_4_1_asterisks = budget_tier != BudgetTier.OVER_50M

    # Table 3.1 & Table 4.1 dynamic generation
    table_3_1_items = build_table_3_1_items(has_mep_equipment=rule_input.has_mep_equipment)
    table_4_1_included, table_4_1_filtered = build_table_4_1_items(budget_tier=budget_tier)

    # Chapter 2 tables differ slightly for public buildings (adds 建築物監造報告表)
    ch2_tables = [
        "監造組織架構圖",
        "表 2.1 監造單位現場人員登錄表",
        "表 2.2 監造組織職掌及工作項目表",
        responsibility_matrix.title,
        "表 2.3 公共工程監造報表",
    ]
    if rule_input.project_type == ProjectType.PUBLIC_BUILDING:
        ch2_tables.append("表 2.4 建築物監造（監督、查核）報告表")

    ch4_tables = [
        "施工計畫審查作業流程圖",
        "施工計畫送審時程管制表",
        "表 4.1 整體施工計畫審查重點表",
    ]
    if include_table_4_2:
        ch4_tables.append("表 4.2 分項工程施工計畫審查重點表")

    chapters: list[ChapterSpec] = [
        ChapterSpec(
            chapter_no=1,
            title="第一章、監造範圍",
            enabled=True,
            required=True,
            orientation=PageOrientation.PORTRAIT,
            tables=["工程概要（8大欄位）", "表 1.1 主要施工項目及數量表"],
        ),
        ChapterSpec(
            chapter_no=2,
            title="第二章、監造組織及權責分工",
            enabled=enable_ch2,
            required=not is_streamlined,
            orientation=PageOrientation.PORTRAIT,
            tables=ch2_tables if enable_ch2 else [],
            notes="150萬～未達1,000萬精簡架構得省略本章" if is_streamlined else "",
        ),
        ChapterSpec(
            chapter_no=3,
            title="第三章、品質計畫審查作業程序",
            enabled=True,
            required=True,
            orientation=PageOrientation.PORTRAIT,
            tables=[
                "品質計畫與品管人員審查流程圖",
                "表 3.1 品質計畫審查重點表",
                "表 3.2 圖說／技術文件審驗申請單與審查意見表",
                "表 3.3 品管人員登錄表",
            ],
            notes="已啟用第 5-5 條運轉類機電設備審查項目" if enable_ch6 else "不含機電設備第 5-5 條",
        ),
        ChapterSpec(
            chapter_no=4,
            title="第四章、施工計畫審查作業程序",
            enabled=True,
            required=True,
            orientation=PageOrientation.PORTRAIT,
            tables=ch4_tables,
            notes=(
                "未達1,000萬：分項施工計畫併入整體施工計畫檢討，且濾除表4.1星號項"
                if is_streamlined
                else (
                    "未達5,000萬：自動濾除表4.1帶＊號非必要項目"
                    if filter_table_4_1_asterisks
                    else "查核金額以上：完整保留表4.1所有13大項（含＊號項）及表4.2"
                )
            ),
        ),
        ChapterSpec(
            chapter_no=5,
            title="第五章、材料與設備抽驗程序及標準",
            enabled=True,
            required=True,
            orientation=PageOrientation.LANDSCAPE,
            tables=[
                "表 5.1 材料設備送審管制總表（橫向）",
                "表 5.2 材料設備檢（試）驗管制總表（橫向）",
                "表 5.3 材料／設備抽（試）驗申請單",
                "表 5.4 材料／設備品質抽（試）驗紀錄表",
                "表 5.8 材料品質檢驗管理標準表（橫向）",
            ],
        ),
        ChapterSpec(
            chapter_no=6,
            title="第六章、設備功能運轉測試抽驗程序及標準",
            enabled=enable_ch6,
            required=enable_ch6,
            orientation=PageOrientation.LANDSCAPE,
            tables=(
                [
                    "機電系統架構圖",
                    "表 6.1 設備功能運轉測試抽驗標準表（單機／系統／整體試運轉與A–E報告）",
                    "表 6.2 各系統設備功能運轉抽測紀錄表",
                ]
                if enable_ch6
                else []
            ),
            notes="條件章節：偵測或設定含運轉類機電設備時啟用" if enable_ch6 else "無運轉類機電設備，省略本章",
        ),
        ChapterSpec(
            chapter_no=7,
            title="第七章、施工抽查程序及標準",
            enabled=True,
            required=True,
            orientation=PageOrientation.MIXED_LANDSCAPE_PORTRAIT,
            tables=[
                "表 7.1 施工抽查項目及檢驗停留點一覽表（直向）",
                "表 7.2 施工抽查標準表（橫向，與表7.3同源渲染）",
                "表 7.3 施工抽查紀錄表（直向，與表7.2同源渲染）",
            ],
        ),
        ChapterSpec(
            chapter_no=8,
            title="第八章、品質稽核",
            enabled=enable_ch8,
            required=budget_tier == BudgetTier.OVER_50M,
            orientation=PageOrientation.PORTRAIT,
            tables=(
                [
                    "品質稽核7步驟流程圖",
                    "品質稽核時程表",
                    "表 8.1 品質稽核通知單",
                    "表 8.2 內部／外部品質稽核查驗表",
                    "表 8.3 品質稽核缺失矯正追蹤紀錄表",
                ]
                if enable_ch8
                else []
            ),
            notes=(
                "查核金額（5,000萬）以上必選章節"
                if budget_tier == BudgetTier.OVER_50M
                else (
                    "1,000萬～未達5,000萬使用者選配啟用"
                    if enable_ch8
                    else "未達查核金額，依規定省略本章"
                )
            ),
        ),
        ChapterSpec(
            chapter_no=9,
            title="第九章、文件紀錄管理系統",
            enabled=enable_ch9,
            required=not is_streamlined,
            orientation=PageOrientation.PORTRAIT,
            tables=(
                [
                    "表 9.1 文件分類與編碼原則表",
                    "收發文及失效文件管制流程圖",
                    "竣工文件紀錄移轉業主清單",
                ]
                if enable_ch9
                else []
            ),
            notes="150萬～未達1,000萬精簡架構得省略本章" if is_streamlined else "",
        ),
        ChapterSpec(
            chapter_no=10,
            title="第十章、職業安全衛生及環境保護",
            enabled=rule_input.include_ext_chapters.ch10_osh_env,
            required=False,
            is_extended=True,
            orientation=PageOrientation.PORTRAIT,
            tables=(
                [
                    "表 10.1 職業安全衛生安全自動檢查實施週期表",
                    "表 10.2 緊急應變人員組織與連絡電話表",
                    "表 10.4–10.16 各項作業安全衛生與環境保護稽查表",
                ]
                if rule_input.include_ext_chapters.ch10_osh_env
                else []
            ),
            notes="實務擴充章節（對齊核定版範本）",
        ),
        ChapterSpec(
            chapter_no=11,
            title="第十一章、汛期工程防災減災計畫",
            enabled=rule_input.include_ext_chapters.ch11_flood_prevention,
            required=False,
            is_extended=True,
            orientation=PageOrientation.PORTRAIT,
            tables=(
                [
                    "表 11.1 汛期工地防災減災自主檢查總表",
                    "表 11.2–11.7 臨時土石堆置／沖淤／排水／擋土／敷蓋／搶災設施抽驗表",
                ]
                if rule_input.include_ext_chapters.ch11_flood_prevention
                else []
            ),
            notes="實務擴充章節（對齊核定版範本）",
        ),
    ]

    enabled_chapter_nos = [ch.chapter_no for ch in chapters if ch.enabled]

    return RuleEvaluationResult(
        budget_amount=budget,
        budget_tier=budget_tier,
        budget_tier_label=BUDGET_TIER_LABELS[budget_tier],
        project_type=rule_input.project_type,
        has_pcm=rule_input.has_pcm,
        has_mep_equipment=rule_input.has_mep_equipment,
        responsibility_matrix=responsibility_matrix,
        chapters=chapters,
        enabled_chapter_nos=enabled_chapter_nos,
        enable_chapter_6=enable_ch6,
        enable_chapter_8=enable_ch8,
        merge_sub_construction_plan=merge_sub_construction_plan,
        include_table_4_2=include_table_4_2,
        filter_table_4_1_asterisks=filter_table_4_1_asterisks,
        table_3_1_items=table_3_1_items,
        table_4_1_included_items=table_4_1_included,
        table_4_1_filtered_out_items=table_4_1_filtered,
        warnings=warnings,
    )
