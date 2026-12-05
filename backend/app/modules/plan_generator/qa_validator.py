"""Automated QA Validator for Public Works Supervision Plans (M3).

Enforces all mandatory blocking rules from .agents/rules/plan-gen-rules.md:
1. Chapter 2 Title-Only Rule: no personal names in staff duty titles/responsibilities
2. Chapter 7 (and Ch. 6) Five Prohibitions:
   (1) Vague check_item
   (2) Non-quantitative standard_quantitative / missing tolerance
   (3) Conflation of check_timing and check_frequency (or vague frequency)
   (4) Vague nonconformity_action
   (5) Vague or missing record_doc
3. Hold-Point Requirement: concealed/critical structural work items must have >= 1 is_hold_point=True
4. Cross-Project Residue & Placeholder Scan: detects leftover project names, agencies, firms, cities/roads, TBD/XX
5. Cross-Chapter Consistency: Ch.1 BOQ <-> Ch.5 Materials <-> Ch.6 MEP <-> Ch.7 Construction specs
"""

from __future__ import annotations

from collections import OrderedDict
from decimal import Decimal
import re
from typing import Iterable

from app.modules.plan_generator.boq_matcher import detect_mep_equipment, normalize_pcces_code
from app.modules.plan_generator.schemas import (
    PlanRenderPayload,
    QaFinding,
    QaSeverity,
    RuleEvaluationResult,
    StdConstructionSpecSchema,
    StdMepTestSpecSchema,
)

# ---------------------------------------------------------------------------
# Category 1: Chapter 2 Personal Name Detection (Title-Only Rule)
# ---------------------------------------------------------------------------

# Common Taiwanese surnames for detecting "姓+名" patterns outside known job titles
_COMMON_SURNAMES = (
    "陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴周徐蘇葉莊呂江何蕭羅高簡朱鍾施游詹沈彭胡余盧潘顏梁趙柯翁魏孫戴范宋方鄧杜傅侯曹薛丁卓阮馬董唐溫藍蔣石古紀姚連馮歐程湯黃田康姜汪白鄒尤巫鐘黎涂龔嚴韓袁金童陸夏柳邵"
)

_ALLOWED_TITLE_TOKENS: tuple[str, ...] = (
    "監造單位負責人",
    "監造主任",
    "現場監造人員",
    "現場監造工程師",
    "機電現場監造人員",
    "機電監造工程師",
    "機電工程師",
    "建築監造人員",
    "土木監造人員",
    "結構技師",
    "電機技師",
    "土木技師",
    "大地技師",
    "建築師",
    "品管主管",
    "品管人員",
    "品管工程師",
    "品管稽核暨文件管制人員",
    "品管稽核人員",
    "文件管制人員",
    "職業安全衛生督導人員",
    "職業安全衛生業務主管",
    "職安衛人員",
    "職安人員",
    "勞安人員",
    "專案計畫主持人",
    "專案經理",
    "計畫主持人",
    "協同主持人",
    "工地主任",
    "工地負責人",
    "專任工程人員",
    "主辦機關",
    "承攬廠商",
    "監造單位",
    "專案管理廠商",
    "監造團隊",
    "監造人員",
    "工程師",
    "主管",
    "技師",
    "稽核人員",
    "稽核組長",
    "負責人",
    "聯絡窗口",
    "管理人員",
    "督導人員",
)

# Explicit name indicators like "姓名：王小明", "（王小明）", "陳先生", "林小姐", "張君"
_EXPLICIT_NAME_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:姓名|人員姓名|擔任人|承辦人)\s*[：:]\s*([\u4e00-\u9fff]{2,4})"),
    re.compile(rf"([{_COMMON_SURNAMES}][\u4e00-\u9fff]{{0,2}}(?:先生|小姐|女士|君))"),
    re.compile(rf"[（(]\s*([{_COMMON_SURNAMES}][\u4e00-\u9fff]{{1,2}})\s*[)）]"),
    re.compile(rf"(?:由|派|指派)\s*([{_COMMON_SURNAMES}][\u4e00-\u9fff]{{1,2}})(?:擔任|負責|兼任)"),
)

# Standalone 2-3 char Chinese string in job_title starting with a surname (e.g., "王大明" or "陳建宏")
_STANDALONE_PERSON_RE = re.compile(rf"^([{_COMMON_SURNAMES}][\u4e00-\u9fff]{{1,2}})$")
_TITLE_PLUS_NAME_RE = re.compile(rf"([^\s：:（(]+?)\s*[：:\-—／/]\s*([{_COMMON_SURNAMES}][\u4e00-\u9fff]{{1,2}})$")


def _is_known_title_or_non_name(candidate: str) -> bool:
    c = candidate.strip()
    if not c:
        return True
    if any(tok in c or c in tok for tok in _ALLOWED_TITLE_TOKENS):
        return True
    # Common non-name engineering words that happen to start with surname characters (e.g., 高壓, 黃土, 白灰, 現場, 施工, 計畫)
    non_name_words = (
        "高壓", "高低壓", "高空", "高架", "高度", "高程", "高速", "黃土", "白灰", "黑煙",
        "防水", "防塵", "防鏽", "防震", "防洪", "防災", "防火", "方格", "方案", "方式", "方法",
        "施工", "施作", "設施", "設備", "設計", "石材", "石膏", "金工", "金屬", "木工", "水電",
        "污水", "給水", "排水", "溫濕", "溫升", "溫度", "江河", "河川", "路面", "路基", "道路",
        "連通", "連動", "連續", "古蹟", "田間", "草皮", "林木", "葉輪", "周界", "周邊", "週期",
        "紀律", "紀錄", "記錄", "程控", "程序", "工程", "工地", "工區", "工作", "工期", "工項",
        "品質", "品管", "安全", "環保", "機電", "結構", "建築", "土木", "大地", "消防", "空調",
        "弱電", "照明", "配電", "鋼筋", "鋼構", "模板", "油漆", "磁磚", "門窗", "土方", "基樁",
        "試驗", "檢驗", "抽驗", "抽查", "稽核", "審查", "核定", "備查", "複查", "追蹤", "歸檔",
        "管理", "管制", "督導", "協調", "會議", "報表", "文件", "圖說", "規範", "標準", "契約",
        "預算", "估驗", "變更", "竣工", "驗收", "移交", "廠商", "機關", "單位", "組織", "職掌",
        "人員", "專職", "兼任", "現場", "定期", "每日", "每週", "每月", "全案", "整體", "分項",
    )
    return any(c == w or c.startswith(w) or w in c for w in non_name_words)


def _detect_personal_names(text: str, *, is_title_field: bool = False) -> list[str]:
    found: list[str] = []
    cleaned = (text or "").strip()
    if not cleaned:
        return found

    for pat in _EXPLICIT_NAME_PATTERNS:
        for m in pat.finditer(cleaned):
            cand = m.group(1).strip()
            if not _is_known_title_or_non_name(cand) and cand not in found:
                found.append(cand)

    if is_title_field:
        m_standalone = _STANDALONE_PERSON_RE.match(cleaned)
        if m_standalone:
            cand = m_standalone.group(1)
            if not _is_known_title_or_non_name(cand) and cand not in found:
                found.append(cand)
        m_sep = _TITLE_PLUS_NAME_RE.match(cleaned)
        if m_sep:
            cand = m_sep.group(2)
            if not _is_known_title_or_non_name(cand) and cand not in found:
                found.append(cand)

    return found


# ---------------------------------------------------------------------------
# Category 2: Chapter 7 Five Prohibitions Patterns
# ---------------------------------------------------------------------------

_VAGUE_CHECK_ITEMS: frozenset[str] = frozenset(
    {
        "品質控制",
        "品質管理",
        "品質維護",
        "品質檢查",
        "施工檢查",
        "施工檢驗",
        "施工品質",
        "施工規劃",
        "一般檢查",
        "材料檢查",
        "材料檢驗",
        "完工檢查",
        "外觀檢查",
        "安全檢查",
        "檢查",
        "抽查",
    }
)

_QUANTITATIVE_RE = re.compile(
    r"(\d|CNS|ASTM|AWS|TAF|UL|TIA|SMACNA|AASHTO|ISO|IEC|IEEE|±|≧|≦|＜|＞|>=|<=|%)"
)

_VAGUE_STANDARD_EXACT: frozenset[str] = frozenset(
    {
        "符合規定",
        "符合規範",
        "符合契約規定",
        "符合設計圖說",
        "依規定辦理",
        "依圖施工",
        "依設計圖說施工",
        "依規範施工",
        "良好",
        "合格",
        "正常",
        "正確",
        "無誤",
        "整潔",
        "平整",
        "牢固",
        "順平",
    }
)

_VAGUE_TOLERANCE_SET: frozenset[str] = frozenset(
    {"", "無", "無規定", "依規定", "依規範", "符合規定", "適當", "合理", "-", "—", "N/A"}
)

_TIMING_ONLY_IN_FREQ: frozenset[str] = frozenset(
    {
        "施工前",
        "施工中",
        "施工後",
        "安裝前",
        "安裝中",
        "安裝後",
        "進場前",
        "進場後",
        "澆置前",
        "澆置中",
        "澆置後",
        "開挖前",
        "開挖後",
        "回填前",
        "封模前",
        "送電前",
        "送電時",
        "完工前",
        "完工後",
        "竣工前",
        "配合實際需要",
        "配合現場需要",
        "視實際需要",
        "視需要",
        "視現場狀況",
        "不定期",
        "隨時",
        "隨機",
        "必要時",
        "依規定",
        "依需要",
    }
)

_FREQ_QUANTIFIER_RE = re.compile(
    r"(\d|每|逐|全檢|全數|全面|全段|全線|全區|全程|各|一次|1次|兩次|2次|三次|3次|%|點|處|組|批|支|根|座|台|部|組|樘|層|間|盤|迴路|棟|區|斷面|株|穴|孔|車|公噸|m²|m³|m2|m3|日|週|月)"
)

_PURE_FREQ_IN_TIMING_RE = re.compile(
    r"^(?:每(?:日|週|月|次|批|層|\d+.*)|100%|全檢|抽查\d+%)$"
)

_VAGUE_ACTION_SET: frozenset[str] = frozenset(
    {
        "依規定辦理",
        "依契約辦理",
        "依規範辦理",
        "依相關規定辦理",
        "修正",
        "改善",
        "改正",
        "重做",
        "重作",
        "重新施作",
        "重新施工",
        "退貨",
        "退料",
        "查修",
        "檢修",
        "修補",
        "調整",
        "處理",
        "不得施作",
        "通知改善",
        "通知廠商改善",
        "要求改善",
        "限期改善",
    }
)

_VAGUE_RECORD_SET: frozenset[str] = frozenset(
    {
        "",
        "無",
        "紀錄",
        "記錄",
        "管理紀錄",
        "檢查紀錄",
        "表單",
        "相關表單",
        "計畫書",
        "施工計畫書",
        "依規定",
        "檔案",
        "文件",
        "備查",
    }
)

_CONCRETE_RECORD_KEYWORDS: tuple[str, ...] = (
    "抽查紀錄表",
    "檢查表",
    "查驗表",
    "測試紀錄",
    "抽測紀錄",
    "試驗報告",
    "檢測報告",
    "校正報告",
    "廠驗報告",
    "出廠證明",
    "認證證明",
    "認可書",
    "認可標示",
    "監測紀錄",
    "測量紀錄",
    "測量表",
    "量測表",
    "檢核表",
    "照片",
    "圖檔",
    "截圖",
    "出貨單",
    "聯單",
    "申請單",
    "簽認表",
    "簽章",
    "核准圖",
    "清點表",
    "報告書",
    "使用許可證",
    "核准公文",
    "熱顯像",
    "訓練紀錄",
    "操作手冊",
    "TAB",
    "Fluke",
    "OTDR",
    "NDT",
)

# ---------------------------------------------------------------------------
# Category 3: Concealed / Critical Work Items Requiring >= 1 Hold Point
# ---------------------------------------------------------------------------

_CRITICAL_WORK_KEYWORDS: tuple[str, ...] = (
    "放樣",
    "開挖",
    "土方",
    "祛水",
    "降水",
    "擋土",
    "鋼板樁",
    "基樁",
    "地質改良",
    "模板",
    "鋼筋",
    "混凝土",
    "鋼構",
    "鋼結構",
    "防水",
    "門窗",
    "帷幕",
    "輕隔間",
    "級配",
    "瀝青",
    "AC",
    "排水",
    "箱涵",
    "側溝",
    "接地",
    "避雷",
    "配管",
    "配線",
    "配電盤",
    "受電盤",
    "弱電",
    "監視",
    "給水",
    "污廢水",
    "污水",
    "消防",
    "火警",
    "空調",
    "冰水",
    "發電機",
    "匯流排",
    "電梯",
    "昇降機",
)

# ---------------------------------------------------------------------------
# Category 4: Cross-Project Residue & Placeholder Patterns
# ---------------------------------------------------------------------------

_PLACEHOLDER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bTBD\b", re.IGNORECASE),
    re.compile(r"\bTODO\b", re.IGNORECASE),
    re.compile(r"XXX+", re.IGNORECASE),
    re.compile(r"(?:XX|〇〇|○○)(?:工程|機關|市|縣|區|路|公司|事務所)"),
    re.compile(r"(?:待填|請填入|範例工程|測試工程案名)"),
)

_TW_CITIES: tuple[str, ...] = (
    "臺北市", "台北市", "新北市", "桃園市", "臺中市", "台中市", "臺南市", "台南市", "高雄市",
    "基隆市", "新竹市", "嘉義市", "新竹縣", "苗栗縣", "彰化縣", "南投縣", "雲林縣", "嘉義縣",
    "屏東縣", "宜蘭縣", "花蓮縣", "臺東縣", "台東縣", "澎湖縣", "金門縣", "連江縣",
)

_CITY_NORMALIZE = {
    "台北市": "臺北市",
    "台中市": "臺中市",
    "台南市": "臺南市",
    "台東縣": "臺東縣",
}

_ROAD_RE = re.compile(r"([\u4e00-\u9fff]{2,5}(?:大道|路|街)(?:[一二三四五六七八九十\d]+段)?)")
_GENERIC_ROADS = frozenset({"臨時道路", "聯絡道路", "施工道路", "便道路", "運輸路線", "既有道路", "周邊道路", "主要道路", "人行道路"})

# Detect other firm/architect/agency names accidentally left over from copy-paste
_FIRM_RE = re.compile(r"([\u4e00-\u9fff]{2,12}(?:建築師事務所|工程顧問有限公司|工程顧問股份有限公司|營造有限公司|營造股份有限公司|機電工程有限公司))")
_PROJECT_NAME_RE = re.compile(r"([\u4e00-\u9fff]{4,24}(?:新建|改建|整修|擴建|改善|二期|三期|統包)工程)")


def _norm_city(city: str) -> str:
    return _CITY_NORMALIZE.get(city, city)


def _extract_cities(text: str) -> set[str]:
    return {_norm_city(c) for c in _TW_CITIES if c in text}


def _extract_roads(text: str) -> set[str]:
    roads = set()
    for m in _ROAD_RE.finditer(text):
        r = m.group(1)
        if r not in _GENERIC_ROADS and not r.endswith("管路") and not r.endswith("迴路") and not r.endswith("水路") and not r.endswith("油路") and not r.endswith("線路") and not r.endswith("鐵路"):
            roads.add(r)
    return roads


# ---------------------------------------------------------------------------
# Rule Checks
# ---------------------------------------------------------------------------


def _check_ch2_title_only(
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    findings: list[QaFinding],
) -> None:
    if 2 not in rules.enabled_chapter_nos:
        return

    for idx, duty in enumerate(payload.staff_duties):
        title_names = _detect_personal_names(duty.job_title, is_title_field=True)
        for name in title_names:
            findings.append(
                QaFinding(
                    rule_code="QA_CH2_PERSONAL_NAME",
                    severity=QaSeverity.ERROR,
                    chapter="第2章 監造組織",
                    field_path=f"staff_duties[{idx}].job_title",
                    message=f"第 2 章工作職掌「職稱」欄位偵測到疑似自然人姓名「{name}」（內容：{duty.job_title}），違反綱要僅列職稱之規定。",
                    suggestion="請移除個人姓名，僅保留職稱（如：監造主任、現場監造人員）；人員姓名請置於表 2.1 人員登錄表。",
                )
            )
        resp_names = _detect_personal_names(duty.responsibilities, is_title_field=False)
        for name in resp_names:
            findings.append(
                QaFinding(
                    rule_code="QA_CH2_PERSONAL_NAME",
                    severity=QaSeverity.ERROR,
                    chapter="第2章 監造組織",
                    field_path=f"staff_duties[{idx}].responsibilities",
                    message=f"第 2 章工作職掌說明欄位偵測到疑似自然人姓名「{name}」，違反綱要職掌僅列職稱禁令。",
                    suggestion="請將具體人名改為職稱描述（如：由監造主任覆核、現場監造人員執行）。",
                )
            )


def _check_single_spec_five_prohibitions(
    *,
    chapter: str,
    field_prefix: str,
    item_label: str,
    check_item: str,
    standard_quantitative: str,
    tolerance: str | None,
    check_timing: str,
    check_frequency: str,
    nonconformity_action: str,
    record_doc: str,
    findings: list[QaFinding],
) -> None:
    ci = (check_item or "").strip()
    std = (standard_quantitative or "").strip()
    timing = (check_timing or "").strip()
    freq = (check_frequency or "").strip()
    action = (nonconformity_action or "").strip()
    rec = (record_doc or "").strip()

    # Prohibition (1): Vague check_item
    if len(ci) < 3 or ci in _VAGUE_CHECK_ITEMS:
        findings.append(
            QaFinding(
                rule_code="QA_CH7_VAGUE_ITEM",
                severity=QaSeverity.ERROR,
                chapter=chapter,
                field_path=f"{field_prefix}.check_item",
                message=f"【{item_label}】管理項目「{ci}」過於空泛，未指明具體抽查部位或標的（違反第 7 章禁忌一）。",
                suggestion="請具體寫明查驗標的，例如「主筋支數、箍筋間距及保護層厚度」或「混凝土坍度與氯離子含量」。",
            )
        )

    # Prohibition (2): Non-quantitative standard or missing tolerance
    if (
        std in _VAGUE_STANDARD_EXACT
        or not _QUANTITATIVE_RE.search(std)
    ):
        findings.append(
            QaFinding(
                rule_code="QA_CH7_NON_QUANTITATIVE",
                severity=QaSeverity.ERROR,
                chapter=chapter,
                field_path=f"{field_prefix}.standard_quantitative",
                message=f"【{item_label} / {ci}】管理標準「{std}」缺乏量化數值、單位或 CNS／工程規範依據（違反第 7 章禁忌二）。",
                suggestion="請補充明確量化數值與容許誤差（例如：±10mm、≧280 kgf/cm²、＜10Ω、符合 CNS 3090）。",
            )
        )

    if tolerance is not None:
        tol = tolerance.strip()
        if tol in _VAGUE_TOLERANCE_SET or not _QUANTITATIVE_RE.search(tol):
            findings.append(
                QaFinding(
                    rule_code="QA_CH7_NON_QUANTITATIVE",
                    severity=QaSeverity.ERROR,
                    chapter=chapter,
                    field_path=f"{field_prefix}.tolerance",
                    message=f"【{item_label} / {ci}】容許誤差「{tol}」缺乏明確量化允收界限（違反第 7 章禁忌二）。",
                    suggestion="請填寫具體容許誤差或允收下限（例如：±5mm、-0/+10mm、零滲漏（0滴））。",
                )
            )

    # Prohibition (3): Conflation of check_timing and check_frequency
    if freq in _TIMING_ONLY_IN_FREQ or not _FREQ_QUANTIFIER_RE.search(freq):
        findings.append(
            QaFinding(
                rule_code="QA_CH7_TIMING_FREQ_CONFLATION",
                severity=QaSeverity.ERROR,
                chapter=chapter,
                field_path=f"{field_prefix}.check_frequency",
                message=f"【{item_label} / {ci}】抽查頻率「{freq}」與抽查時機混淆或缺乏量化比率／次數（違反第 7 章禁忌三）。",
                suggestion="請填寫量化抽查頻率（例如：每100 m³抽驗1組、每層抽查20%且不少於5處、逐處100%全檢）。",
            )
        )
    if _PURE_FREQ_IN_TIMING_RE.match(timing):
        findings.append(
            QaFinding(
                rule_code="QA_CH7_TIMING_FREQ_CONFLATION",
                severity=QaSeverity.ERROR,
                chapter=chapter,
                field_path=f"{field_prefix}.check_timing",
                message=f"【{item_label} / {ci}】抽查時機「{timing}」誤填為頻率描述（違反第 7 章禁忌三）。",
                suggestion="請填寫明確施工節點時機（例如：綁紮完成封模澆置前、試壓完成封牆前）。",
            )
        )

    # Prohibition (4): Vague nonconformity_action
    if action in _VAGUE_ACTION_SET or len(action) < 8:
        findings.append(
            QaFinding(
                rule_code="QA_CH7_VAGUE_ACTION",
                severity=QaSeverity.ERROR,
                chapter=chapter,
                field_path=f"{field_prefix}.nonconformity_action",
                message=f"【{item_label} / {ci}】不符合處置「{action}」過於含糊，未說明具體改善、退料或複查管制方式（違反第 7 章禁忌四）。",
                suggestion="請寫明具體處置與複查條件（例如：原車退料運離工地並開立不合格品管制單；拆模重組並複查合格始准澆置）。",
            )
        )

    # Prohibition (5): Vague or missing record_doc
    if rec in _VAGUE_RECORD_SET or not any(kw in rec for kw in _CONCRETE_RECORD_KEYWORDS):
        findings.append(
            QaFinding(
                rule_code="QA_CH7_VAGUE_RECORD",
                severity=QaSeverity.ERROR,
                chapter=chapter,
                field_path=f"{field_prefix}.record_doc",
                message=f"【{item_label} / {ci}】管理紀錄「{rec}」未指明具體表單名稱與佐證文件（違反第 7 章禁忌五）。",
                suggestion="請明確指明表單與佐證（例如：施工抽查紀錄表、現場量測照片、TAF試驗報告）。",
            )
        )


def _check_ch7_and_ch6_specs(
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    findings: list[QaFinding],
) -> None:
    grouped: OrderedDict[str, list[tuple[int, StdConstructionSpecSchema]]] = OrderedDict()
    for idx, spec in enumerate(payload.construction_specs):
        grouped.setdefault(spec.work_item_name, []).append((idx, spec))
        _check_single_spec_five_prohibitions(
            chapter="第7章 施工抽查標準",
            field_prefix=f"construction_specs[{idx}]",
            item_label=spec.work_item_name,
            check_item=spec.check_item,
            standard_quantitative=spec.standard_quantitative,
            tolerance=spec.tolerance,
            check_timing=spec.check_timing,
            check_frequency=spec.check_frequency,
            nonconformity_action=spec.nonconformity_action,
            record_doc=spec.record_doc,
            findings=findings,
        )

    # Category 3: Hold-point check for concealed or critical work items + phase completeness warning
    for work_name, indexed_specs in grouped.items():
        specs = [s for _, s in indexed_specs]
        is_critical = any(s.is_concealed_or_critical for s in specs) or any(
            kw in work_name for kw in _CRITICAL_WORK_KEYWORDS
        )
        if is_critical and not any(s.is_hold_point for s in specs):
            first_idx = indexed_specs[0][0]
            findings.append(
                QaFinding(
                    rule_code="QA_CH7_MISSING_HOLD_POINT",
                    severity=QaSeverity.ERROR,
                    chapter="第7章 施工抽查標準",
                    field_path=f"construction_specs[{first_idx}]",
                    message=f"隱蔽部位或重要結構／機電工項「{work_name}」未設定任何檢驗停留點（is_hold_point=True）。",
                    suggestion="請於該分項關鍵隱蔽或澆置／封閉前節點至少勾選 1 項檢驗停留點（輸出將自動加註＊號並彙整至表 7.1）。",
                )
            )

        phases = {s.phase.value for s in specs}
        missing_phases = {"施工前", "施工中", "施工後"} - phases
        if missing_phases:
            findings.append(
                QaFinding(
                    rule_code="QA_CH7_INCOMPLETE_PHASES",
                    severity=QaSeverity.WARNING,
                    chapter="第7章 施工抽查標準",
                    field_path=f"construction_specs[{indexed_specs[0][0]}]",
                    message=f"分項工項「{work_name}」缺少施工階段：{'、'.join(sorted(missing_phases))}。",
                    suggestion="建議補齊施工前、施工中、施工後三階段抽查標準以完整銜接表 7.2 與表 7.3。",
                )
            )

    # Also apply five prohibitions to Ch. 6 MEP test specs when Chapter 6 is enabled
    if rules.enable_chapter_6:
        for idx, m_spec in enumerate(payload.mep_test_specs):
            _check_single_spec_five_prohibitions(
                chapter="第6章 設備功能運轉",
                field_prefix=f"mep_test_specs[{idx}]",
                item_label=f"{m_spec.equipment_category}-{m_spec.test_stage.value}",
                check_item=m_spec.check_item,
                standard_quantitative=m_spec.standard_quantitative,
                tolerance=None,
                check_timing=m_spec.check_timing,
                check_frequency=m_spec.check_frequency,
                nonconformity_action=m_spec.nonconformity_action,
                record_doc=m_spec.record_doc,
                findings=findings,
            )


def _iter_scannable_texts(payload: PlanRenderPayload) -> Iterable[tuple[str, str, str]]:
    """Yield (chapter, field_path, text) tuples across the entire supervision plan."""
    ov = payload.overview
    yield ("第1章 監造範圍", "overview.project_name", ov.project_name)
    yield ("第1章 監造範圍", "overview.owner_agency", ov.owner_agency)
    yield ("第1章 監造範圍", "overview.project_location", ov.project_location)
    yield ("第1章 監造範圍", "overview.design_unit", ov.design_unit)
    yield ("第1章 監造範圍", "overview.supervision_unit", ov.supervision_unit)
    yield ("第1章 監造範圍", "overview.contractor_name", ov.contractor_name)
    if ov.site_environment_summary:
        yield ("第1章 監造範圍", "overview.site_environment_summary", ov.site_environment_summary)

    for i, item in enumerate(payload.boq_items):
        yield ("第1章 監造範圍", f"boq_items[{i}].description", item.description)

    for i, duty in enumerate(payload.staff_duties):
        yield ("第2章 監造組織", f"staff_duties[{i}].responsibilities", duty.responsibilities)

    for i, rc in enumerate(payload.review_comments):
        yield ("前言 審查意見對照表", f"review_comments[{i}].comment", rc.comment)
        yield ("前言 審查意見對照表", f"review_comments[{i}].response", rc.response)

    for i, ms in enumerate(payload.material_specs):
        yield ("第5章 材料設備抽驗", f"material_specs[{i}].spec_standard", ms.spec_standard)

    for i, cs in enumerate(payload.construction_specs):
        yield ("第7章 施工抽查標準", f"construction_specs[{i}].standard_quantitative", cs.standard_quantitative)
        yield ("第7章 施工抽查標準", f"construction_specs[{i}].nonconformity_action", cs.nonconformity_action)

    for i, ts in enumerate(payload.mep_test_specs):
        yield ("第6章 設備功能運轉", f"mep_test_specs[{i}].standard_quantitative", ts.standard_quantitative)


def _check_cross_project_residue(
    payload: PlanRenderPayload,
    findings: list[QaFinding],
    known_other_project_tokens: list[str] | None = None,
) -> None:
    ov = payload.overview
    own_cities = _extract_cities(ov.project_location) | _extract_cities(ov.project_name)
    own_roads = _extract_roads(ov.project_location)
    own_entities = {
        ov.project_name.strip(),
        ov.owner_agency.strip(),
        ov.design_unit.strip(),
        ov.supervision_unit.strip(),
        ov.contractor_name.strip(),
    }
    extra_tokens = [t.strip() for t in (known_other_project_tokens or []) if t and t.strip()]

    for chapter, field_path, text in _iter_scannable_texts(payload):
        if not text:
            continue

        # 1. Explicit known previous-project tokens
        for tok in extra_tokens:
            if tok in text and tok not in own_entities:
                findings.append(
                    QaFinding(
                        rule_code="QA_CROSS_PROJECT_RESIDUE",
                        severity=QaSeverity.ERROR,
                        chapter=chapter,
                        field_path=field_path,
                        message=f"偵測到殘留之他案字詞「{tok}」，疑為複製前案範本未置換乾淨。",
                        suggestion=f"請將「{tok}」替換為本案（{ov.project_name}）正確資訊。",
                    )
                )

        # 2. Unfilled placeholders (TBD / XX工程 / 待填)
        for pat in _PLACEHOLDER_PATTERNS:
            m = pat.search(text)
            if m:
                findings.append(
                    QaFinding(
                        rule_code="QA_PLACEHOLDER_RESIDUE",
                        severity=QaSeverity.ERROR,
                        chapter=chapter,
                        field_path=field_path,
                        message=f"偵測到未填寫之佔位符「{m.group(0)}」。",
                        suggestion="請補齊本案實際內容，禁止留存佔位符送審。",
                    )
                )
                break

        # 3. Conflicting city/county name compared to overview.project_location
        if own_cities and field_path != "overview.project_location":
            found_cities = _extract_cities(text)
            foreign_cities = found_cities - own_cities
            for fc in sorted(foreign_cities):
                findings.append(
                    QaFinding(
                        rule_code="QA_CROSS_PROJECT_RESIDUE",
                        severity=QaSeverity.ERROR,
                        chapter=chapter,
                        field_path=field_path,
                        message=f"偵測到異地縣市「{fc}」，與本案工程地點（{ov.project_location}）不符，疑為他案殘留。",
                        suggestion=f"請確認並修正為本案工程地點（{ov.project_location}）。",
                    )
                )

        # 4. Conflicting street/road name compared to overview.project_location
        if own_roads and field_path != "overview.project_location":
            found_roads = _extract_roads(text)
            foreign_roads = found_roads - own_roads
            for fr in sorted(foreign_roads):
                findings.append(
                    QaFinding(
                        rule_code="QA_CROSS_PROJECT_RESIDUE",
                        severity=QaSeverity.ERROR,
                        chapter=chapter,
                        field_path=field_path,
                        message=f"偵測到與本案工程地點不符之路名「{fr}」，疑為他案複製殘留。",
                        suggestion=f"請核對本案地址（{ov.project_location}）並移除他案路名。",
                    )
                )

        # 5. Foreign engineering firm / architect / contractor name
        if field_path not in {"overview.design_unit", "overview.supervision_unit", "overview.contractor_name"}:
            for m in _FIRM_RE.finditer(text):
                firm = m.group(1)
                if not any(firm in ent or ent in firm for ent in own_entities if ent):
                    findings.append(
                        QaFinding(
                            rule_code="QA_CROSS_PROJECT_RESIDUE",
                            severity=QaSeverity.ERROR,
                            chapter=chapter,
                            field_path=field_path,
                            message=f"偵測到非本案契約單位名稱「{firm}」，疑為他案複製殘留。",
                            suggestion="請核對設計、監造與承攬廠商欄位，移除非本案單位名稱。",
                        )
                    )

        # 6. Foreign complete project name (e.g. "某某大樓新建工程")
        if field_path != "overview.project_name":
            for m in _PROJECT_NAME_RE.finditer(text):
                pname = m.group(1)
                if pname not in ov.project_name and ov.project_name not in pname:
                    findings.append(
                        QaFinding(
                            rule_code="QA_CROSS_PROJECT_RESIDUE",
                            severity=QaSeverity.ERROR,
                            chapter=chapter,
                            field_path=field_path,
                            message=f"偵測到非本案標案名稱「{pname}」，疑為他案複製殘留。",
                            suggestion=f"請更正為本案工程名稱「{ov.project_name}」。",
                        )
                    )


def _check_cross_chapter_consistency(
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    findings: list[QaFinding],
    config_budget_amount: Decimal | None = None,
) -> None:
    # 1. Budget consistency between config and Chapter 1 overview
    if config_budget_amount is not None and config_budget_amount != payload.overview.contract_amount:
        findings.append(
            QaFinding(
                rule_code="QA_XCHAP_BUDGET_MISMATCH",
                severity=QaSeverity.WARNING,
                chapter="第1章 監造範圍",
                field_path="overview.contract_amount",
                message=f"第 1 章工程概要契約金額（{payload.overview.contract_amount:,}元）與系統預算設定（{config_budget_amount:,}元）不一致。",
                suggestion="請確認是否為預算金額與決標契約金額之差異，並於工程概要加註說明。",
            )
        )

    # 2. Ch.1 BOQ must drive Ch.5 and Ch.7
    if payload.boq_items and not payload.material_specs:
        findings.append(
            QaFinding(
                rule_code="QA_XCHAP_EMPTY_CORE_SPECS",
                severity=QaSeverity.ERROR,
                chapter="第5章 材料設備抽驗",
                field_path="material_specs",
                message="第 1 章已匯入主要工項，但第 5 章表 5.1／表 5.2 材料設備清單為空。",
                suggestion="請執行 PCCES 工項比對或手動新增本案主要材料設備送審與檢試驗項目。",
            )
        )

    if payload.boq_items and not payload.construction_specs:
        findings.append(
            QaFinding(
                rule_code="QA_XCHAP_EMPTY_CORE_SPECS",
                severity=QaSeverity.ERROR,
                chapter="第7章 施工抽查標準",
                field_path="construction_specs",
                message="第 1 章已匯入主要工項，但第 7 章表 7.2／表 7.3 施工抽查標準為空。",
                suggestion="請執行 PCCES 工項比對或使用 AI 草擬／人工新增各分項抽查標準。",
            )
        )

    # 3. Ch.6 MEP flag consistency
    if rules.enable_chapter_6 and not payload.mep_test_specs:
        findings.append(
            QaFinding(
                rule_code="QA_XCHAP_MEP_MISMATCH",
                severity=QaSeverity.ERROR,
                chapter="第6章 設備功能運轉",
                field_path="mep_test_specs",
                message="系統已啟用第 6 章（含運轉類機電設備），但表 6.1 設備功能運轉抽驗標準為空。",
                suggestion="請自機電標準庫載入對應設備之單機／系統／整體試運轉標準。",
            )
        )

    detected_mep, triggers = detect_mep_equipment(payload.boq_items)
    if detected_mep and not rules.has_mep_equipment:
        findings.append(
            QaFinding(
                rule_code="QA_XCHAP_MEP_MISMATCH",
                severity=QaSeverity.ERROR,
                chapter="第6章 設備功能運轉",
                field_path="config.has_mep_equipment",
                message=f"第 1 章工項偵測到運轉類機電設備（{', '.join(triggers[:3])}），但規則設定未啟用第 6 章與表 3.1 第 5-5 條。",
                suggestion="請將設定檔 has_mep_equipment 切換為 True 以自動啟用第 6 章與機電測試審查要項。",
            )
        )

    # 4. Check Ch.1 major BOQ items coverage in Ch.7 construction_specs (Warning)
    if payload.boq_items and payload.construction_specs:
        for idx, item in enumerate(payload.boq_items):
            if not item.is_major_item:
                continue
            norm_code = normalize_pcces_code(item.pcces_code)
            desc_upper = item.description.upper()
            covered = False
            for spec in payload.construction_specs:
                norm_pref = normalize_pcces_code(spec.pcces_code_prefix)
                if norm_code and norm_pref and norm_code.startswith(norm_pref):
                    covered = True
                    break
                kws = list(spec.keywords_json or []) + [spec.work_item_name]
                if any(kw and kw.upper() in desc_upper for kw in kws):
                    covered = True
                    break
            if not covered:
                findings.append(
                    QaFinding(
                        rule_code="QA_XCHAP_UNCOVERED_BOQ",
                        severity=QaSeverity.WARNING,
                        chapter="第1章／第7章 跨章一致性",
                        field_path=f"boq_items[{idx}]",
                        message=f"第 1 章主要工項「{item.item_no} {item.description}」於第 7 章尚未對應任何施工抽查標準。",
                        suggestion="請檢視是否為特殊工項，可透過 M4 AI 輔助草擬或手動補建抽查標準。",
                    )
                )


def run_qa_validation(
    payload: PlanRenderPayload,
    rules: RuleEvaluationResult,
    *,
    config_budget_amount: Decimal | None = None,
    known_other_project_tokens: list[str] | None = None,
) -> tuple[int, int, list[QaFinding]]:
    """Run all 5 QA validation categories and return (error_count, warning_count, findings)."""
    findings: list[QaFinding] = []

    _check_ch2_title_only(payload, rules, findings)
    _check_ch7_and_ch6_specs(payload, rules, findings)
    _check_cross_project_residue(payload, findings, known_other_project_tokens=known_other_project_tokens)
    _check_cross_chapter_consistency(payload, rules, findings, config_budget_amount=config_budget_amount)

    error_count = sum(1 for f in findings if f.severity == QaSeverity.ERROR)
    warning_count = sum(1 for f in findings if f.severity == QaSeverity.WARNING)
    return error_count, warning_count, findings
