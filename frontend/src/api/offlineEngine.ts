import seedData from "../data/seedStandards.json";
import type {
  BoqItemInput,
  BoqMatchHit,
  BoqMatchSummary,
  BudgetTier,
  ChapterSpec,
  DraftStatus,
  LlmDraftConstructionResponse,
  LlmPolishOverviewResponse,
  PlanApprovalSyncResponse,
  PlanDraftRead,
  PlanExportResponse,
  PlanRenderPayload,
  ProjectControlRegistersResponse,
  ProjectOverview,
  ProjectType,
  QaFinding,
  QaPreviewResponse,
  ResponsibilityMatrixInfo,
  ReviewCommentItem,
  RuleEngineInput,
  RuleEvaluationResult,
  StandardsSummary,
  StdConstructionSpec,
  StdMaterialSpec,
  StdMepTestSpec,
  Table31Item,
  Table41Item,
  UserRole,
} from "../types/plan";

const MATERIAL_SPECS = seedData.material_specs as StdMaterialSpec[];
const CONSTRUCTION_SPECS = seedData.construction_specs as StdConstructionSpec[];
const MEP_TEST_SPECS = seedData.mep_test_specs as StdMepTestSpec[];

const STORAGE_DRAFTS_KEY = "spg_offline_drafts_v1";
const STORAGE_REGISTERS_KEY = "spg_offline_registers_v1";

// ---------------------------------------------------------------------------
// RBAC Guards (mirrors backend/app/core/security.py)
// ---------------------------------------------------------------------------

function assertView(role: UserRole): void {
  if (role === "contractor") {
    throw new Error("承商無權存取或檢視監造計畫書編撰模組。");
  }
}

function assertEdit(role: UserRole): void {
  if (!["admin", "supervision_manager", "site_supervisor"].includes(role)) {
    throw new Error("僅限監造主管、現場監造或系統管理員執行計畫書編修與檢核。");
  }
}

function assertApprove(role: UserRole): void {
  if (!["admin", "supervision_manager", "owner"].includes(role)) {
    throw new Error("僅限監造主管、業主或系統管理員執行計畫書核定定版。");
  }
}

// ---------------------------------------------------------------------------
// M1: 4D Regulatory Rule Engine (BigInt exact NTD comparisons)
// ---------------------------------------------------------------------------

const T_50M = 50_000_000n;
const T_10M = 10_000_000n;
const T_1_5M = 1_500_000n;

function parseNtd(raw: string): bigint {
  const digits = (raw || "0").replace(/[^\d]/g, "");
  return BigInt(digits || "0");
}

function classifyTier(amount: bigint): BudgetTier {
  if (amount >= T_50M) return "over_50m";
  if (amount >= T_10M) return "between_10m_and_50m";
  return "between_1_5m_and_10m";
}

const TIER_LABELS: Record<BudgetTier, string> = {
  over_50m: "查核金額以上（5,000萬元以上）",
  between_10m_and_50m: "1,000萬元以上未達5,000萬元",
  between_1_5m_and_10m: "公告金額150萬元以上未達1,000萬元（精簡架構）",
};

function selectMatrix(projectType: ProjectType, hasPcm: boolean): ResponsibilityMatrixInfo {
  const isBldg = projectType === "public_building";
  const parties = hasPcm
    ? ["主辦機關", "專案管理廠商（PCM）", "監造單位", "承攬廠商"]
    : ["主辦機關", "監造單位", "承攬廠商"];
  return {
    code: `${projectType}_${hasPcm ? "with_pcm" : "without_pcm"}`,
    title: `${isBldg ? "公有建築物" : "公共工程"}施工階段契約約定權責分工表（${
      hasPcm ? "有" : "無"
    }委託專案管理廠商）`,
    project_type: projectType,
    has_pcm: hasPcm,
    parties,
    template_key: `${projectType}_${hasPcm ? "pcm" : "no_pcm"}`,
  };
}

const TABLE_4_1_MASTER: Array<[string, string, string, string, boolean]> = [
  ["一", "工程概述", "1-1", "列出工程主要施工項目、材料規格、工法並概估數量。", false],
  ["一", "工程概述", "1-2", "契約特定專有名詞與語義是否適當定義清楚。", false],
  ["二", "開工前置作業", "2-1", "依設計圖說之地質調查或土壤分析資料進行詳細研判與複勘。", false],
  ["二", "開工前置作業", "2-2", "對工址內地上用地、障礙物與既有設施提出調查及處置說明。", false],
  ["二", "開工前置作業", "2-3", "對工址內地下管線、障礙物數量、位置及深度提出調查與保護方式。", false],
  ["二", "開工前置作業", "2-4", "＊蒐集工址附近歷年氣溫、降雨、颱風及河川流域水文資料供計畫參考。", true],
  ["二", "開工前置作業", "2-5", "＊對可能受開挖或施工影響之鄰房提出現況鑑定檢查做法。", true],
  ["三", "施工作業管理", "3-1", "工地組織是否包含必要人員並明訂責任職掌。", false],
  ["三", "施工作業管理", "3-2", "＊分別對勞動力市場及主要物料供應市場進行調查評估。", true],
  ["三", "施工作業管理", "3-3", "檢討主要施工機具與設備需求數量並提出合理推估依據。", false],
  ["三", "施工作業管理", "3-4", "配合工址特性詳實規劃整體施工順序，並納入臨時道路及附屬設施。", false],
  ["三", "施工作業管理", "3-5", "納入主辦機關行政規定、協調會議規劃及各項書圖審查流程。", false],
  ["四", "進度管理", "4-1", "施工預定進度表是否標示要徑項目及計算基準。", false],
  ["四", "進度管理", "4-2", "施工前協調會議結論是否納入進度與介面管理。", false],
  ["四", "進度管理", "4-3", "明訂各項進度檢討與界面協調會議召開時機及原則。", false],
  ["四", "進度管理", "4-4", "說明進度落後預警門檻、異常分析與趕工處置方式。", false],
  ["五", "假設工程計畫", "5-1", "工區配置考量車輛動線、材料運輸、加工區與堆置區。", false],
  ["五", "假設工程計畫", "5-2", "整地計畫與工區配置相符，並說明舊有建物與障礙物清除方式。", false],
  ["五", "假設工程計畫", "5-3", "＊規劃臨時房舍、臨時用地、臨時道路及便橋之設置與復原。", true],
  ["五", "假設工程計畫", "5-4", "＊合理預估及計算施工臨時用電容量與安全配置。", true],
  ["五", "假設工程計畫", "5-5", "＊規劃臨時給排水設施（飲水、盥洗、工程用水及污水處理排放）。", true],
  ["六", "施工測量", "6-1", "提出控制測量方法、基準點引測及相關參考精度。", false],
  ["六", "施工測量", "6-2", "提出施工測量與放樣方法、檢核頻率及項目。", false],
  ["六", "施工測量", "6-3", "＊依設計圖說提出原地面收方測量方式與計價依據。", true],
  ["七", "施工區域排水系統", "7-1", "＊調查工址現有灌排水系統關聯性並規劃臨時排水系統。", true],
  ["七", "施工區域排水系統", "7-2", "＊規劃施工中擋水、截水及抽排水措施。", true],
  ["七", "施工區域排水系統", "7-3", "＊如涉河川橋梁或堤防，依需求提出防洪方式、破堤計畫及應變措施。", true],
  ["八", "分項工程施工計畫", "8-1", "依契約及工程特性擬訂分項工程施工計畫清單。", false],
  ["八", "分項工程施工計畫", "8-2", "說明各分項工程施工計畫間之施工順序與界面關聯。", false],
  ["八", "分項工程施工計畫", "8-3", "擬訂分項工程施工計畫提送審查時程管制表。", false],
  ["九", "職業安全衛生管理計畫", "9-1", "訂定職安衛組織架構圖及各單位人員安全衛生職掌。", false],
  ["九", "職業安全衛生管理計畫", "9-2", "提出協議組織運作方式、危害告知及承攬管理機制。", false],
  ["九", "職業安全衛生管理計畫", "9-3", "訂定職安衛教育訓練類別、對象、人數與實施計畫。", false],
  ["九", "職業安全衛生管理計畫", "9-4", "訂定自動檢查程序、檢查表格及執行結果覆核機制。", false],
  ["九", "職業安全衛生管理計畫", "9-5", "檢討職安衛設施細項並對應契約安全衛生經費。", false],
  ["十", "緊急應變及防災計畫", "10-1", "建構完整緊急應變編組與各類災害處理標準作業程序。", false],
  ["十", "緊急應變及防災計畫", "10-2", "建立緊急應變連絡網、醫療救援與機關通報流程。", false],
  ["十", "緊急應變及防災計畫", "10-3", "考量汛期颱風豪雨影響，擬訂防汛整備、演練與自主抽查紀錄表。", false],
  ["十", "緊急應變及防災計畫", "10-4", "＊針對施工潛在重大災害進行風險評估與防救演習計畫。", true],
  ["十一", "環境保護執行計畫", "11-1", "＊訂定環保管理組織與專責人員工作職掌。", true],
  ["十一", "環境保護執行計畫", "11-2", "＊依噪音管制標準訂定低噪音工法與噪音減輕對策。", true],
  ["十一", "環境保護執行計畫", "11-3", "＊依振動控制標準訂定降低振動施工方法與對策。", true],
  ["十一", "環境保護執行計畫", "11-4", "＊依水污染防治標準訂定裸露地表與作業廢水處理對策。", true],
  ["十一", "環境保護執行計畫", "11-5", "＊依廢棄物清理法訂定剩餘土石方與營建廢棄物清運對策。", true],
  ["十一", "環境保護執行計畫", "11-6", "＊依空氣污染防制標準訂定防塵網、灑水與洗車台對策。", true],
  ["十一", "環境保護執行計畫", "11-7", "＊提出對工址周邊陸域及水域動植物生態影響減輕措施。", true],
  ["十二", "施工交通維持及安全管制措施", "12-1", "＊歸納工程相關道路交通與安全管制法令規章。", true],
  ["十二", "施工交通維持及安全管制措施", "12-2", "充分說明交通維持與安全管制措施並附必要交維圖說。", false],
  ["十二", "施工交通維持及安全管制措施", "12-3", "檢討運輸路線限制條件、容許車型與時段管制。", false],
  ["十三", "移交管理計畫", "13-1", "明確條列竣工後擬移交主辦機關之竣工圖說與文件紀錄清單。", false],
  ["十三", "移交管理計畫", "13-2", "規劃設備操作維護教育訓練計畫項目、時數與辦理時程。", false],
];

export function evaluateRulesOffline(role: UserRole, input: RuleEngineInput): RuleEvaluationResult {
  assertView(role);
  const amount = parseNtd(input.budget_amount);
  const tier = classifyTier(amount);
  const warnings: string[] = [];
  if (amount < T_1_5M) {
    warnings.push(
      `工程預算 ${amount.toLocaleString("zh-TW")} 元未達公告金額（1,500,000 元），系統比照 150 萬～未達 1,000 萬元精簡架構生成。`
    );
  }
  const isStreamlined = tier === "between_1_5m_and_10m";
  const enableCh2 = !isStreamlined;
  const enableCh6 = input.has_mep_equipment;
  const enableCh9 = !isStreamlined;
  let enableCh8 = false;
  if (tier === "over_50m") {
    enableCh8 = true;
  } else if (tier === "between_10m_and_50m") {
    enableCh8 = Boolean(input.include_audit_chapter);
  } else if (input.include_audit_chapter) {
    warnings.push("工程未達 1,000 萬元採精簡架構，已自動省略第 8 章品質稽核。");
  }

  const filterAsterisks = tier !== "over_50m";
  const matrix = selectMatrix(input.project_type, input.has_pcm);

  const table31: Table31Item[] = [
    { item_code: "1", chapter_title: "計畫概要", review_points: ["涵蓋8大工程概要欄位與名詞定義"], is_mep_conditional: false, enabled: true },
    { item_code: "2", chapter_title: "管理責任與品管組織", review_points: ["品管人數與資格符合契約規定"], is_mep_conditional: false, enabled: true },
    { item_code: "3", chapter_title: "施工要領", review_points: ["含施工步驟、流程圖與檢驗停留點"], is_mep_conditional: false, enabled: true },
    { item_code: "4", chapter_title: "品質管理標準", review_points: ["含量化標準、容許誤差與頻率"], is_mep_conditional: false, enabled: true },
    { item_code: "5", chapter_title: "材料及施工檢驗程序", review_points: ["含送審、TAF抽驗與不合格退料流程"], is_mep_conditional: false, enabled: true },
    ...(enableCh6
      ? [{ item_code: "5-5", chapter_title: "設備功能運轉檢測程序及標準（機電專用）", review_points: ["單機／系統／整體三階段與A–E報告"], is_mep_conditional: true, enabled: true }]
      : []),
    { item_code: "6", chapter_title: "自主檢查表", review_points: ["與品質管理標準一致"], is_mep_conditional: false, enabled: true },
    { item_code: "7", chapter_title: "不合格品之管制", review_points: ["區隔儲存與追蹤改善"], is_mep_conditional: false, enabled: true },
    { item_code: "8", chapter_title: "矯正與預防措施", review_points: ["根因分析與成效評估"], is_mep_conditional: false, enabled: true },
    { item_code: "9", chapter_title: "內部品質稽核", review_points: ["稽核時程與7步驟流程"], is_mep_conditional: false, enabled: true },
    { item_code: "10", chapter_title: "文件紀錄管理系統", review_points: ["分類編碼、失效防誤用與移交清單"], is_mep_conditional: false, enabled: true },
  ];

  const t41Included: Table41Item[] = [];
  const t41Filtered: Table41Item[] = [];
  for (const [catNo, catTitle, itemNo, desc, isAst] of TABLE_4_1_MASTER) {
    const inc = !(filterAsterisks && isAst);
    const obj: Table41Item = {
      category_no: catNo,
      category_title: catTitle,
      item_no: itemNo,
      description: desc,
      is_asterisk: isAst,
      included: inc,
    };
    if (inc) t41Included.push(obj);
    else t41Filtered.push(obj);
  }

  const chapters: ChapterSpec[] = [
    { chapter_no: 1, title: "第一章、監造範圍", enabled: true, required: true, is_extended: false, orientation: "portrait", tables: ["工程概要（8大欄位）", "表 1.1 主要施工項目及數量表"], notes: "" },
    { chapter_no: 2, title: "第二章、監造組織及權責分工", enabled: enableCh2, required: !isStreamlined, is_extended: false, orientation: "portrait", tables: enableCh2 ? ["監造組織架構圖", "表 2.1 工作職掌表", matrix.title] : [], notes: "" },
    { chapter_no: 3, title: "第三章、品質計畫審查作業程序", enabled: true, required: true, is_extended: false, orientation: "portrait", tables: ["品質計畫審查流程圖", "表 3.1 品質計畫審查重點表"], notes: "" },
    { chapter_no: 4, title: "第四章、施工計畫審查作業程序", enabled: true, required: true, is_extended: false, orientation: "portrait", tables: isStreamlined ? ["施工計畫審查流程圖", "表 4.1 整體施工計畫審查重點表"] : ["施工計畫審查流程圖", "表 4.1 整體施工計畫審查重點表", "表 4.2 分項工程施工計畫審查重點表"], notes: "" },
    { chapter_no: 5, title: "第五章、材料與設備抽驗程序及標準", enabled: true, required: true, is_extended: false, orientation: "landscape", tables: ["表 5.1 送審管制總表", "表 5.2 檢試驗管制總表"], notes: "" },
    { chapter_no: 6, title: "第六章、設備功能運轉測試抽驗程序及標準", enabled: enableCh6, required: enableCh6, is_extended: false, orientation: "landscape", tables: enableCh6 ? ["機電系統架構圖", "表 6.1 設備功能運轉抽驗標準表"] : [], notes: "" },
    { chapter_no: 7, title: "第七章、施工抽查程序及標準", enabled: true, required: true, is_extended: false, orientation: "mixed_landscape_portrait", tables: ["表 7.1 檢驗停留點一覽表", "表 7.2 施工抽查標準表（橫）", "表 7.3 施工抽查紀錄表（直）"], notes: "" },
    { chapter_no: 8, title: "第八章、品質稽核", enabled: enableCh8, required: tier === "over_50m", is_extended: false, orientation: "portrait", tables: enableCh8 ? ["品質稽核7步驟流程圖", "內外部品質稽核查對表"] : [], notes: "" },
    { chapter_no: 9, title: "第九章、文件紀錄管理系統", enabled: enableCh9, required: !isStreamlined, is_extended: false, orientation: "portrait", tables: enableCh9 ? ["表 9.1 文件編碼分類表", "竣工紀錄移轉清單"] : [], notes: "" },
    { chapter_no: 10, title: "第十章、職業安全衛生及環境保護", enabled: input.include_ext_chapters.ch10_osh_env, required: false, is_extended: true, orientation: "portrait", tables: input.include_ext_chapters.ch10_osh_env ? ["表 10.1 自動檢查週期表", "表 10.2 職安衛與環保稽查表"] : [], notes: "實務擴充章節" },
    { chapter_no: 11, title: "第十一章、汛期工程防災減災計畫", enabled: input.include_ext_chapters.ch11_flood_prevention, required: false, is_extended: true, orientation: "portrait", tables: input.include_ext_chapters.ch11_flood_prevention ? ["表 11.1 汛期防災自主檢查總表（含表11.2–11.7）"] : [], notes: "實務擴充章節" },
  ];

  return {
    budget_amount: amount.toString(),
    budget_tier: tier,
    budget_tier_label: TIER_LABELS[tier],
    project_type: input.project_type,
    has_pcm: input.has_pcm,
    has_mep_equipment: input.has_mep_equipment,
    responsibility_matrix: matrix,
    chapters,
    enabled_chapter_nos: chapters.filter((c) => c.enabled).map((c) => c.chapter_no),
    enable_chapter_6: enableCh6,
    enable_chapter_8: enableCh8,
    merge_sub_construction_plan: isStreamlined,
    include_table_4_2: !isStreamlined,
    filter_table_4_1_asterisks: filterAsterisks,
    table_3_1_items: table31,
    table_4_1_included_items: t41Included,
    table_4_1_filtered_out_items: t41Filtered,
    warnings,
  };
}

// ---------------------------------------------------------------------------
// M1: PCCES Dual BOQ Matcher & MEP Detector
// ---------------------------------------------------------------------------

const MEP_KEYWORDS = [
  "發電機", "泵浦", "幫浦", "抽水機", "空調", "冰水主機", "電梯", "昇降機",
  "消防", "火警", "受信總機", "配電盤", "受電盤", "控制盤", "匯流排",
  "污水處理", "糞尿污水", "消毒設備", "儀控", "監控", "弱電", "監視系統", "CCTV",
];
const MEP_PREFIXES = ["113", "142", "151", "153", "157", "158", "162", "164", "167", "168"];

function normCode(code: string): string {
  return (code || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase();
}

function isMepItem(item: BoqItemInput): boolean {
  const c = normCode(item.pcces_code);
  if (c && MEP_PREFIXES.some((p) => c.startsWith(p))) return true;
  const d = (item.description || "").toUpperCase();
  return MEP_KEYWORDS.some((kw) => d.includes(kw.toUpperCase()));
}

export function getStandardsSummaryOffline(role: UserRole): StandardsSummary {
  assertView(role);
  const workItems = new Set(CONSTRUCTION_SPECS.map((s) => s.work_item_name));
  return {
    material_specs: MATERIAL_SPECS.length,
    construction_specs: CONSTRUCTION_SPECS.length,
    construction_work_items: workItems.size,
    mep_test_specs: MEP_TEST_SPECS.length,
  };
}

export function matchBoqOffline(role: UserRole, items: BoqItemInput[]): BoqMatchSummary {
  assertEdit(role);
  const mepTriggers: string[] = [];
  const hits: BoqMatchHit[] = [];
  const unmatched: BoqItemInput[] = [];

  const selMat = new Map<string, StdMaterialSpec>();
  const selConst = new Map<string, StdConstructionSpec>();
  const selMep = new Map<string, StdMepTestSpec>();

  const workGroups = new Map<string, StdConstructionSpec[]>();
  for (const s of CONSTRUCTION_SPECS) {
    const arr = workGroups.get(s.work_item_name) || [];
    arr.push(s);
    workGroups.set(s.work_item_name, arr);
  }
  const mepGroups = new Map<string, StdMepTestSpec[]>();
  for (const t of MEP_TEST_SPECS) {
    const arr = mepGroups.get(t.equipment_category) || [];
    arr.push(t);
    mepGroups.set(t.equipment_category, arr);
  }

  for (const item of items) {
    const nc = normCode(item.pcces_code);
    const du = (item.description || "").toUpperCase();
    const mep = isMepItem(item);
    if (mep) mepTriggers.push(`${item.item_no} ${item.description}`.trim());

    let anyP = false;
    let anyK = false;
    const matNames: string[] = [];
    const workNames: string[] = [];
    const mepCats: string[] = [];

    for (const m of MATERIAL_SPECS) {
      const mp = normCode(m.pcces_code_prefix);
      const bp = Boolean(nc && mp && nc.startsWith(mp));
      const bk = (m.keywords_json || []).some((k) => k && du.includes(k.toUpperCase()));
      if (bp || bk) {
        anyP = anyP || bp;
        anyK = anyK || bk;
        selMat.set(m.material_name, m);
        if (!matNames.includes(m.material_name)) matNames.push(m.material_name);
      }
    }

    for (const [wName, rows] of workGroups.entries()) {
      const rep = rows[0];
      const mp = normCode(rep.pcces_code_prefix);
      const kws = [...(rep.keywords_json || []), wName];
      const bp = Boolean(nc && mp && nc.startsWith(mp));
      const bk = kws.some((k) => k && du.includes(k.toUpperCase()));
      if (bp || bk) {
        anyP = anyP || bp;
        anyK = anyK || bk;
        workNames.push(wName);
        rows.forEach((r, idx) => selConst.set(`${wName}#${idx}`, r));
      }
    }

    for (const [cat, rows] of mepGroups.entries()) {
      const rep = rows[0];
      const mp = normCode(rep.pcces_code_prefix);
      const kws = [...(rep.keywords_json || []), cat];
      const bp = Boolean(nc && mp && nc.startsWith(mp));
      const bk = kws.some((k) => k && du.includes(k.toUpperCase()));
      if (bp || bk) {
        anyP = anyP || bp;
        anyK = anyK || bk;
        mepCats.push(cat);
        rows.forEach((r, idx) => selMep.set(`${cat}#${idx}`, r));
      }
    }

    if (matNames.length || workNames.length || mepCats.length) {
      hits.push({
        item_no: item.item_no,
        pcces_code: item.pcces_code,
        description: item.description,
        match_method: anyP && anyK ? "both" : anyP ? "pcces_prefix" : "keyword",
        matched_material_names: matNames,
        matched_work_item_names: workNames,
        matched_mep_categories: mepCats,
        is_mep_equipment: mep,
      });
    } else {
      unmatched.push(item);
    }
  }

  return {
    total_items: items.length,
    matched_count: hits.length,
    unmatched_count: unmatched.length,
    detected_mep_equipment: mepTriggers.length > 0 || selMep.size > 0,
    mep_trigger_items: mepTriggers,
    hits,
    unmatched_items: unmatched,
    material_specs: [...selMat.values()],
    construction_specs: [...selConst.values()],
    mep_test_specs: [...selMep.values()],
  };
}

// ---------------------------------------------------------------------------
// M3: QA Validator (5 Error Categories)
// ---------------------------------------------------------------------------

const QUANT_RE = /(\d|CNS|ASTM|AWS|TAF|UL|TIA|SMACNA|AASHTO|ISO|IEC|IEEE|±|≧|≦|＜|＞|>=|<=|%)/;
const VAGUE_ITEMS = new Set(["品質控制", "品質管理", "品質維護", "施工檢查", "施工檢驗", "一般檢查", "施工規劃"]);
const VAGUE_STDS = new Set(["符合規定", "符合規範", "符合契約規定", "符合設計圖說", "依規定辦理", "良好", "合格", "正常", "無誤"]);
const VAGUE_TOLS = new Set(["", "無", "依規定", "依規範", "符合規定", "適當", "-", "—"]);
const BAD_FREQS = new Set(["施工前", "施工中", "施工後", "安裝前", "安裝中", "安裝後", "配合實際需要", "視需要", "不定期", "隨時", "隨機", "必要時"]);
const VAGUE_ACTIONS = new Set(["依規定辦理", "依契約辦理", "修正", "改善", "重做", "重新施作", "退貨", "查修", "限期改善"]);
const VAGUE_RECORDS = new Set(["", "無", "紀錄", "記錄", "管理紀錄", "表單", "相關表單", "計畫書", "施工計畫書"]);
const SURNAME_SEP_RE = /[：:\-—／/]\s*([陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴周徐蘇葉莊呂江何蕭羅高簡朱鍾施游詹沈彭胡余盧潘顏梁趙柯翁魏孫戴范宋方鄧杜傅侯曹薛丁][\u4e00-\u9fff]{1,2})$/;
const HONORIFIC_RE = /([陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴周徐蘇葉莊呂江何蕭羅高簡朱鍾施游詹沈彭胡余盧潘顏梁趙柯翁魏孫戴范宋方鄧杜傅侯曹薛丁][\u4e00-\u9fff]{0,2}(?:先生|小姐|女士|君))/;
const PLACEHOLDER_RE = /(\bTBD\b|\bTODO\b|XXX+|(?:XX|〇〇|○○)(?:工程|機關|市|縣|區|路|公司|事務所)|待填|請填入)/i;
const TW_CITIES = ["臺北市", "台北市", "新北市", "桃園市", "臺中市", "台中市", "臺南市", "台南市", "高雄市", "基隆市", "新竹市", "嘉義市", "新竹縣", "苗栗縣", "彰化縣", "南投縣", "雲林縣", "嘉義縣", "屏東縣", "宜蘭縣", "花蓮縣", "臺東縣", "台東縣"];

const normCity = (c: string) => c.replace("台北市", "臺北市").replace("台中市", "臺中市").replace("台南市", "臺南市").replace("台東縣", "臺東縣");

export function runQaOffline(
  role: UserRole,
  ruleInput: RuleEngineInput,
  payload: PlanRenderPayload,
  knownTokens: string[]
): QaPreviewResponse {
  assertEdit(role);
  const rules = evaluateRulesOffline(role, ruleInput);
  const findings: QaFinding[] = [];

  // 1. Ch.2 Personal Name check
  if (rules.enabled_chapter_nos.includes(2)) {
    payload.staff_duties.forEach((d, idx) => {
      const m1 = d.job_title.match(SURNAME_SEP_RE) || d.job_title.match(HONORIFIC_RE);
      if (m1) {
        findings.push({
          rule_code: "QA_CH2_PERSONAL_NAME",
          severity: "error",
          chapter: "第2章 監造組織",
          field_path: `staff_duties[${idx}].job_title`,
          message: `第 2 章工作職掌「職稱」欄位偵測到疑似自然人姓名「${m1[1]}」，違反僅列職稱禁令。`,
          suggestion: "請移除個人姓名，僅保留職稱（如監造主任、現場監造人員）。",
        });
      }
      const m2 = d.responsibilities.match(HONORIFIC_RE);
      if (m2) {
        findings.push({
          rule_code: "QA_CH2_PERSONAL_NAME",
          severity: "error",
          chapter: "第2章 監造組織",
          field_path: `staff_duties[${idx}].responsibilities`,
          message: `第 2 章工作職掌說明欄位偵測到疑似自然人姓名「${m2[1]}」。`,
          suggestion: "請改以職稱描述工作職掌。",
        });
      }
    });
  }

  // 2. Ch.7 Five Prohibitions & 3. Hold Points
  const byWork = new Map<string, Array<{ idx: number; spec: StdConstructionSpec }>>();
  payload.construction_specs.forEach((s, idx) => {
    const arr = byWork.get(s.work_item_name) || [];
    arr.push({ idx, spec: s });
    byWork.set(s.work_item_name, arr);

    if (s.check_item.trim().length < 3 || VAGUE_ITEMS.has(s.check_item.trim())) {
      findings.push({
        rule_code: "QA_CH7_VAGUE_ITEM",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${idx}].check_item`,
        message: `【${s.work_item_name}】管理項目「${s.check_item}」過於空泛（禁忌一）。`,
        suggestion: "請具體指明查驗部位或構件項目。",
      });
    }
    if (VAGUE_STDS.has(s.standard_quantitative.trim()) || !QUANT_RE.test(s.standard_quantitative)) {
      findings.push({
        rule_code: "QA_CH7_NON_QUANTITATIVE",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${idx}].standard_quantitative`,
        message: `【${s.work_item_name} / ${s.check_item}】管理標準缺乏量化數值或規範標準（禁忌二）。`,
        suggestion: "請補充具體量化數值、單位或 CNS 規範。",
      });
    }
    if (VAGUE_TOLS.has(s.tolerance.trim()) || !QUANT_RE.test(s.tolerance)) {
      findings.push({
        rule_code: "QA_CH7_NON_QUANTITATIVE",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${idx}].tolerance`,
        message: `【${s.work_item_name} / ${s.check_item}】容許誤差缺乏量化允收界限（禁忌二）。`,
        suggestion: "請填寫具體容許誤差（例如 ±5mm）。",
      });
    }
    if (BAD_FREQS.has(s.check_frequency.trim())) {
      findings.push({
        rule_code: "QA_CH7_TIMING_FREQ_CONFLATION",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${idx}].check_frequency`,
        message: `【${s.work_item_name} / ${s.check_item}】抽查頻率「${s.check_frequency}」與抽查時機混淆或欠量化（禁忌三）。`,
        suggestion: "請填寫量化頻率（如每層抽查20%、100%全檢）。",
      });
    }
    if (VAGUE_ACTIONS.has(s.nonconformity_action.trim()) || s.nonconformity_action.trim().length < 8) {
      findings.push({
        rule_code: "QA_CH7_VAGUE_ACTION",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${idx}].nonconformity_action`,
        message: `【${s.work_item_name} / ${s.check_item}】不符合處置過於含糊（禁忌四）。`,
        suggestion: "請寫明退料、拆改及複查合格後方可續作之具體處置。",
      });
    }
    if (VAGUE_RECORDS.has(s.record_doc.trim()) || s.record_doc.trim().length < 5) {
      findings.push({
        rule_code: "QA_CH7_VAGUE_RECORD",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${idx}].record_doc`,
        message: `【${s.work_item_name} / ${s.check_item}】管理紀錄未指明具體表單與佐證（禁忌五）。`,
        suggestion: "請指明抽查紀錄表、現場量測照片或試驗報告。",
      });
    }
  });

  for (const [wName, list] of byWork.entries()) {
    const isCritical = list.some((x) => x.spec.is_concealed_or_critical);
    if (isCritical && !list.some((x) => x.spec.is_hold_point)) {
      findings.push({
        rule_code: "QA_CH7_MISSING_HOLD_POINT",
        severity: "error",
        chapter: "第7章 施工抽查標準",
        field_path: `construction_specs[${list[0].idx}]`,
        message: `隱蔽或重要工項「${wName}」未設定任何檢驗停留點（is_hold_point=true）。`,
        suggestion: "請於步驟 4 至少勾選 1 筆檢驗停留點（＊）。",
      });
    }
  }

  // 4. Cross-project residue & placeholder scan
  const ownCities = new Set(
    TW_CITIES.filter((c) => payload.overview.project_location.includes(c)).map(normCity)
  );
  const scanPairs: Array<[string, string, string]> = [
    ["第1章 監造範圍", "overview.site_environment_summary", payload.overview.site_environment_summary],
    ...payload.review_comments.map((r, i): [string, string, string] => [
      "前言 審查意見",
      `review_comments[${i}].comment`,
      `${r.comment} ${r.response}`,
    ]),
  ];
  for (const [ch, fp, text] of scanPairs) {
    if (!text) continue;
    const pm = text.match(PLACEHOLDER_RE);
    if (pm) {
      findings.push({
        rule_code: "QA_PLACEHOLDER_RESIDUE",
        severity: "error",
        chapter: ch,
        field_path: fp,
        message: `偵測到未填寫之佔位符「${pm[0]}」。`,
        suggestion: "請補齊本案實際內容。",
      });
    }
    for (const tok of knownTokens) {
      if (tok && text.includes(tok)) {
        findings.push({
          rule_code: "QA_CROSS_PROJECT_RESIDUE",
          severity: "error",
          chapter: ch,
          field_path: fp,
          message: `偵測到殘留之他案字詞「${tok}」。`,
          suggestion: `請更正為本案（${payload.overview.project_name}）資訊。`,
        });
      }
    }
    if (ownCities.size > 0) {
      for (const c of TW_CITIES) {
        if (text.includes(c) && !ownCities.has(normCity(c))) {
          findings.push({
            rule_code: "QA_CROSS_PROJECT_RESIDUE",
            severity: "error",
            chapter: ch,
            field_path: fp,
            message: `偵測到異地縣市「${normCity(c)}」，與本案地點（${payload.overview.project_location}）不符。`,
            suggestion: "請移除他案地點資訊。",
          });
          break;
        }
      }
    }
  }

  // 5. Cross-chapter consistency
  if (payload.boq_items.length > 0 && payload.construction_specs.length === 0) {
    findings.push({
      rule_code: "QA_XCHAP_EMPTY_CORE_SPECS",
      severity: "error",
      chapter: "第7章 施工抽查標準",
      field_path: "construction_specs",
      message: "第 1 章已有工項，但第 7 章抽查標準為空，請先回步驟 3 執行 PCCES 雙重比對。",
      suggestion: "前往步驟 3 執行比對以自動展開標準。",
    });
  }
  if (rules.enable_chapter_6 && payload.mep_test_specs.length === 0) {
    findings.push({
      rule_code: "QA_XCHAP_MEP_MISMATCH",
      severity: "error",
      chapter: "第6章 設備功能運轉",
      field_path: "mep_test_specs",
      message: "已啟用第 6 章機電運轉測試，但表 6.1 機電測試標準為空。",
      suggestion: "請回步驟 3 執行工項比對展開機電測試標準，或關閉機電旗標。",
    });
  }

  const error_count = findings.filter((f) => f.severity === "error").length;
  const warning_count = findings.filter((f) => f.severity === "warning").length;
  return { passed: error_count === 0, error_count, warning_count, findings };
}

// ---------------------------------------------------------------------------
// M4 Offline Graceful Fallback
// ---------------------------------------------------------------------------

export function polishOverviewOffline(role: UserRole): LlmPolishOverviewResponse {
  assertEdit(role);
  return {
    status: "fallback_manual",
    requires_human_review: true,
    requires_manual_entry: true,
    attempts: 1,
    polished_summary: null,
    key_site_constraints: [],
    validation_errors: ["目前為 Netlify 純前端示範模式，尚未連接後端 FastAPI 與 LLM API 金鑰。"],
    guidance_message: "已安全退回人工編修。連接 FastAPI 後端並設定 GEMINI_API_KEY 或 LLM_API_KEY 即可啟用受約束 AI 潤飾。",
  };
}

export function draftConstructionOffline(role: UserRole): LlmDraftConstructionResponse {
  assertEdit(role);
  return {
    status: "fallback_manual",
    requires_human_review: true,
    requires_manual_entry: true,
    attempts: 1,
    specs: [],
    validation_errors: ["目前為 Netlify 純前端示範模式，尚未連接後端 FastAPI 與 LLM API 金鑰。"],
    guidance_message: "請前往步驟 4 點選「手動新增抽查標準」，或連接後端容器以啟用受約束 AI 草擬。",
  };
}

// ---------------------------------------------------------------------------
// M5 & M6 LocalStorage Drafts, HTML Printable Export, and Control Registers
// ---------------------------------------------------------------------------

function readDrafts(): PlanDraftRead[] {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_DRAFTS_KEY) || "[]") as PlanDraftRead[];
  } catch {
    return [];
  }
}

function writeDrafts(drafts: PlanDraftRead[]): void {
  localStorage.setItem(STORAGE_DRAFTS_KEY, JSON.stringify(drafts));
}

export function listDraftsOffline(role: UserRole): PlanDraftRead[] {
  assertView(role);
  return readDrafts().sort((a, b) => b.id - a.id);
}

export function createDraftOffline(
  role: UserRole,
  ruleInput: RuleEngineInput,
  renderPayload: PlanRenderPayload
): PlanDraftRead {
  assertEdit(role);
  const drafts = readDrafts();
  const nextId = drafts.length ? Math.max(...drafts.map((d) => d.id)) + 1 : 1;
  const rules = evaluateRulesOffline(role, ruleInput);
  const now = new Date().toISOString();
  const draft: PlanDraftRead = {
    id: nextId,
    project_id: 101,
    config_id: 1,
    version_no: renderPayload.version_no,
    status: "草稿",
    snapshot_json: {
      render_payload: renderPayload,
      rule_evaluation: rules,
    },
    review_comments_json: renderPayload.review_comments,
    docx_path: `offline://draft_${nextId}.docx`,
    odt_path: `offline://draft_${nextId}.odt`,
    pdf_path: `offline://draft_${nextId}.pdf`,
    created_by: role,
    approved_by: null,
    approved_at: null,
    created_at: now,
    updated_at: now,
  };
  writeDrafts([draft, ...drafts]);
  return draft;
}

export function updateReviewCommentsOffline(
  role: UserRole,
  draftId: number,
  comments: ReviewCommentItem[],
  status?: DraftStatus
): PlanDraftRead {
  assertView(role);
  if (status === "已核定") {
    throw new Error("請透過核定定版專用按鈕執行核定程序。");
  }
  const drafts = readDrafts();
  const idx = drafts.findIndex((d) => d.id === draftId);
  if (idx < 0) throw new Error("找不到監造計畫書草稿。");
  const updated: PlanDraftRead = {
    ...drafts[idx],
    review_comments_json: comments,
    status: status || drafts[idx].status,
    updated_at: new Date().toISOString(),
  };
  drafts[idx] = updated;
  writeDrafts(drafts);
  return updated;
}

export function exportDraftOffline(role: UserRole, draftId: number): PlanExportResponse {
  assertEdit(role);
  const draft = readDrafts().find((d) => d.id === draftId);
  if (!draft) throw new Error("找不到監造計畫書草稿。");
  const html = buildPrintableHtml(draft);
  const size = new Blob([html]).size;
  return {
    draft_id: draft.id,
    version_no: draft.version_no,
    docx_path: `offline://supervision_plan_v${draft.version_no}.doc`,
    odt_path: `offline://supervision_plan_v${draft.version_no}.html`,
    pdf_path: `offline://supervision_plan_v${draft.version_no}.print.html`,
    docx_size: size,
    odt_size: size,
    pdf_size: size,
    pdf_page_count: (draft.snapshot_json.rule_evaluation?.enabled_chapter_nos.length || 5) + 4,
  };
}

export function buildPrintableHtml(draft: PlanDraftRead): string {
  const rp = draft.snapshot_json.render_payload;
  const re = draft.snapshot_json.rule_evaluation;
  const ov: ProjectOverview | undefined = rp?.overview;
  const cover = rp?.cover_config;
  const approval = rp?.approval_sheet;
  const constSpecs = rp?.construction_specs || [];
  const matSpecs = rp?.material_specs || [];

  const subDate = rp?.submission_date || new Date().toISOString().slice(0, 10);
  const dateMatch = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(subDate);
  const rocYear = dateMatch ? Number(dateMatch[1]) - 1911 : new Date().getFullYear() - 1911;
  const rocMonth = dateMatch ? Number(dateMatch[2]) : new Date().getMonth() + 1;
  const rocDay = dateMatch ? Number(dateMatch[3]) : new Date().getDate();
  const rocYearMonth = cover?.roc_date_text?.trim() || `中華民國${rocYear}年${rocMonth}月`;
  const rocCompact =
    approval?.submission_date_roc?.trim() ||
    `${rocYear}${String(rocMonth).padStart(2, "0")}${String(rocDay).padStart(2, "0")}`;

  const ownerLabel = cover?.owner_agency_label || "主辦機關";
  const unitMode = cover?.unit_display_mode || "combined";
  const unitLabel = cover?.design_supervision_label || "設計/監造單位";
  const designUnit = ov?.design_unit || "";
  const supervisionUnit = ov?.supervision_unit || "";
  const combinedUnit =
    designUnit.trim() === supervisionUnit.trim()
      ? supervisionUnit
      : `${designUnit} ／ ${supervisionUnit}`;
  const unitLinesHtml =
    unitMode === "separate"
      ? `<div>設計單位：${designUnit}</div><div>監造單位：${supervisionUnit}</div>`
      : `<div>${unitLabel}：${combinedUnit}</div>`;

  const approvalAgency = approval?.approval_agency?.trim() || ov?.owner_agency || "";
  const submissionCount = approval?.submission_count ?? draft.version_no;
  const resubmitBox = approval?.review_result === "resubmit" ? "☑" : "□";
  const approvedBox = approval?.review_result === "approved" ? "☑" : "□";

  const rows72 = constSpecs
    .map(
      (s) => `<tr>
        <td>${s.work_item_name}</td>
        <td>${s.phase}</td>
        <td>${s.is_hold_point ? "＊" : ""}${s.check_item}</td>
        <td>${s.standard_quantitative}（容許誤差：${s.tolerance}）</td>
        <td>${s.check_timing}</td>
        <td>${s.check_frequency}</td>
        <td>${s.nonconformity_action}</td>
        <td>${s.record_doc}</td>
      </tr>`
    )
    .join("");

  const rows51 = matSpecs
    .map(
      (m, i) => `<tr>
        <td>${i + 1}</td>
        <td>${m.pcces_code_prefix}</td>
        <td>${m.material_name}</td>
        <td>${m.spec_standard}</td>
        <td>${m.need_sampling ? "是" : "否"}</td>
        <td>${m.sampling_frequency}</td>
      </tr>`
    )
    .join("");

  return `<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8" />
<title>${ov?.project_name || "監造計畫書"}（第 ${draft.version_no} 版）</title>
<style>
  @page { size: A4 portrait; margin: 2cm; }
  body { font-family: "DFKai-SB", "BiauKai", "標楷體", "TW-Kai", "AR PL UKai TW", serif; color: #000; margin: 24px; line-height: 1.55; }
  h1, h2 { color: #143656; border-bottom: 2px solid #143656; padding-bottom: 4px; }
  table { width: 100%; border-collapse: collapse; margin: 12px 0 20px; font-size: 12px; }
  th, td { border: 1px solid #999; padding: 6px; vertical-align: top; }
  th { background: #143656; color: #fff; }
  .banner { background: #eef4fa; border: 1px solid #c9dcef; padding: 10px; font-size: 12px; margin-bottom: 16px; }
  .page-break { page-break-after: always; }
  .cover { min-height: 24cm; display: flex; flex-direction: column; justify-content: space-between; text-align: center; padding: 1cm 0; }
  .cover-proj { font-size: 28pt; font-weight: 700; border: none; color: #000; }
  .cover-title { font-size: 46pt; font-weight: 700; letter-spacing: 0.12em; }
  .cover-meta { font-size: 16pt; line-height: 2; }
  .cover-date { font-size: 18pt; letter-spacing: 0.15em; }
  table.approval { border: 1.5pt solid #000; table-layout: fixed; }
  table.approval td { border: 0.75pt solid #000; font-size: 11.5pt; color: #000; vertical-align: middle; }
  .vert { writing-mode: vertical-rl; text-orientation: upright; text-align: center; letter-spacing: 0.12em; }
  @media print { .banner { display: none; } }
</style></head><body>
<div class="banner"><strong>Netlify 離線匯出預覽（標楷體）：</strong>此檔可直接以瀏覽器「列印 → 另存 PDF」或由 Word 開啟；連接 FastAPI Docker 後端即可產生原生 .docx／.odt／.pdf 直橫分節檔與 300 DPI Graphviz 圖表。</div>
<section class="cover page-break">
  <h1 class="cover-proj">${ov?.project_name || ""}</h1>
  <div>
    <div class="cover-title">${cover?.document_title || "監造計畫"}</div>
    ${cover?.subtitle?.trim() ? `<div style="font-size:16pt;font-weight:700;margin-top:12pt;">${cover.subtitle.trim()}</div>` : ""}
  </div>
  <div class="cover-meta">
    <div>${ownerLabel}：${ov?.owner_agency || ""}</div>
    ${unitLinesHtml}
  </div>
  <div class="cover-date">${rocYearMonth}</div>
</section>
<section class="page-break">
  <h2 style="text-align:center;border:none;color:#000;font-size:16pt;">${approval?.sheet_title || "監造計畫送審核章表"}</h2>
  <p style="font-size:12pt;">工程名稱：${ov?.project_name || ""}</p>
  <table class="approval">
    <colgroup><col style="width:8%" /><col style="width:9%" /><col style="width:60%" /><col style="width:23%" /></colgroup>
    <tbody>
      <tr style="height:1.6cm;"><td rowspan="2" class="vert"><strong>監造單位</strong></td><td rowspan="2" class="vert">${supervisionUnit}</td><td>提報次數：第 ${submissionCount} 次<br/>提報日期：${rocCompact}</td><td style="text-align:center;"><strong>簽章欄</strong></td></tr>
      <tr style="height:5.5cm;"><td style="text-align:center;vertical-align:bottom;">${approval?.company_stamp_hint || "【蓋公司章】"}</td><td style="vertical-align:top;font-size:9.5pt;">${approval?.supervisor_sign_hint || "【技師、監造主管均應簽章並簽署日期】"}</td></tr>
      <tr style="height:1cm;"><td rowspan="4" class="vert"><strong>核定機關</strong></td><td rowspan="4" class="vert">${approvalAgency}</td><td style="text-align:center;"><strong>審查意見</strong></td><td style="text-align:center;"><strong>簽章欄</strong></td></tr>
      <tr style="height:4.5cm;"><td style="vertical-align:top;white-space:pre-wrap;">${approval?.review_opinion || ""}</td><td rowspan="3" style="vertical-align:top;font-size:9.5pt;">${approval?.agency_sign_hint || "【承辦人及課室主管均應簽章並簽署日期】"}</td></tr>
      <tr style="height:1cm;"><td style="text-align:center;"><strong>審查結果</strong></td></tr>
      <tr style="height:4cm;"><td>${resubmitBox}依修正意見重新提報<br/>（限定提報日期：${approval?.resubmit_deadline || "　　　　　"}）<br/>${approvedBox}同意核定<br/>核定日期：${approval?.approval_date || ""}<br/>核定文號：${approval?.approval_doc_no || ""}</td></tr>
    </tbody>
  </table>
  <p style="font-size:10.5pt;">${approval?.footer_note || "【監造計畫書經主辦機關核定後，應函覆監造單位，俾利據以辦理監造工作】"}</p>
</section>
<h1>${ov?.project_name || ""} — 監造計畫書（第 ${draft.version_no} 版・${draft.status}）</h1>
<p><strong>主辦機關：</strong>${ov?.owner_agency || ""} ｜ <strong>地點：</strong>${ov?.project_location || ""} ｜ <strong>預算級距：</strong>${re?.budget_tier_label || ""}</p>
<p><strong>權責分工表：</strong>${re?.responsibility_matrix.title || ""}</p>
<h2>第五章 表 5.1／5.2 材料與設備管制總表</h2>
<table><thead><tr><th>項次</th><th>PCCES</th><th>材料名稱</th><th>規範標準</th><th>取樣</th><th>頻率</th></tr></thead><tbody>${rows51}</tbody></table>
<h2>第七章 表 7.2／表 7.3 同源施工抽查標準表（＊為檢驗停留點）</h2>
<table><thead><tr><th>分項工程</th><th>階段</th><th>管理項目</th><th>量化標準與容許誤差</th><th>時機</th><th>頻率</th><th>不符合處置</th><th>管理紀錄</th></tr></thead><tbody>${rows72}</tbody></table>
</body></html>`;
}

export function downloadExportOffline(
  role: UserRole,
  draftId: number,
  fmt: "docx" | "odt" | "pdf"
): void {
  assertView(role);
  const draft = readDrafts().find((d) => d.id === draftId);
  if (!draft) throw new Error("找不到監造計畫書草稿。");
  const html = buildPrintableHtml(draft);

  if (fmt === "pdf") {
    const win = window.open("", "_blank");
    if (win) {
      win.document.write(html);
      win.document.close();
      win.focus();
      setTimeout(() => win.print(), 300);
      return;
    }
  }
  const mime = fmt === "docx" ? "application/msword;charset=utf-8" : "text/html;charset=utf-8";
  const ext = fmt === "docx" ? "doc" : "html";
  const blob = new Blob(["\ufeff", html], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `supervision_plan_draft${draftId}_v${draft.version_no}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function approveDraftOffline(
  role: UserRole,
  draftId: number,
  approvedBy: string,
  knownTokens: string[]
): PlanApprovalSyncResponse {
  assertApprove(role);
  const drafts = readDrafts();
  const idx = drafts.findIndex((d) => d.id === draftId);
  if (idx < 0) throw new Error("找不到監造計畫書草稿。");
  const draft = drafts[idx];
  if (draft.status === "已核定") {
    throw new Error(`草稿 #${draft.id} 已完成核定定版，不可重複回寫。`);
  }
  const rp = draft.snapshot_json.render_payload;
  const re = draft.snapshot_json.rule_evaluation;
  if (!rp || !re) throw new Error("草稿快照資料不完整。");

  const qa = runQaOffline(
    "admin",
    {
      budget_amount: re.budget_amount,
      project_type: re.project_type,
      has_pcm: re.has_pcm,
      has_mep_equipment: re.has_mep_equipment,
      include_audit_chapter: re.enable_chapter_8,
      include_ext_chapters: {
        ch10_osh_env: re.enabled_chapter_nos.includes(10),
        ch11_flood_prevention: re.enabled_chapter_nos.includes(11),
      },
    },
    rp,
    knownTokens
  );
  if (qa.error_count > 0) {
    throw new Error(`QA 防呆檢核未通過（共 ${qa.error_count} 件紅燈 Error），系統已阻擋核定定版，請先修正。`);
  }

  const now = new Date().toISOString();
  draft.status = "已核定";
  draft.approved_by = approvedBy;
  draft.approved_at = now;
  drafts[idx] = draft;
  writeDrafts(drafts);

  const supPlanId = draft.id;
  const workNames = [...new Set(rp.construction_specs.map((s) => s.work_item_name))];

  const plan_submissions = [
    {
      id: 1,
      project_id: draft.project_id,
      supervision_plan_id: supPlanId,
      plan_category: "品質計畫",
      plan_name: "整體品質計畫書（含品管人員登錄表）",
      due_timing: "開工前 15 日曆天",
      review_basis: "表 3.1 品質計畫審查重點表",
      status: "待提送",
    },
    {
      id: 2,
      project_id: draft.project_id,
      supervision_plan_id: supPlanId,
      plan_category: "整體施工計畫",
      plan_name: re.merge_sub_construction_plan ? "整體施工計畫書（含分項檢討）" : "整體施工計畫書",
      due_timing: "開工前 15 日曆天",
      review_basis: "表 4.1 整體施工計畫審查重點表",
      status: "待提送",
    },
    ...(re.merge_sub_construction_plan
      ? []
      : workNames.map((w, i) => ({
          id: i + 3,
          project_id: draft.project_id,
          supervision_plan_id: supPlanId,
          plan_category: "分項施工計畫",
          plan_name: `${w}分項施工計畫書`,
          due_timing: "該分項開工前 15 日曆天",
          review_basis: "表 4.2 分項工程施工計畫審查重點表",
          status: "待提送",
        }))),
  ];

  const material_submissions = rp.material_specs.map((m, i) => ({
    id: i + 1,
    project_id: draft.project_id,
    supervision_plan_id: supPlanId,
    pcces_code_prefix: m.pcces_code_prefix,
    material_name: m.material_name,
    spec_standard: m.spec_standard,
    need_sampling: m.need_sampling,
    need_factory_inspect: m.need_factory_inspect,
    required_docs_json: m.required_docs_json,
    status: "待送審",
  }));

  const inspection_tests = [
    ...rp.material_specs.map((m, i) => ({
      id: i + 1,
      project_id: draft.project_id,
      supervision_plan_id: supPlanId,
      register_type: "材料檢試驗",
      pcces_code_prefix: m.pcces_code_prefix,
      item_name: m.material_name,
      test_timing: m.sampling_timing,
      test_frequency: m.sampling_frequency,
      standard_summary: m.spec_standard,
      status: "待抽驗",
    })),
    ...(re.enable_chapter_6
      ? rp.mep_test_specs.map((t, i) => ({
          id: rp.material_specs.length + i + 1,
          project_id: draft.project_id,
          supervision_plan_id: supPlanId,
          register_type: "機電功能試運轉",
          pcces_code_prefix: t.pcces_code_prefix,
          item_name: `${t.equipment_category}（${t.test_stage}）— ${t.check_item}`,
          test_timing: t.check_timing,
          test_frequency: t.check_frequency,
          standard_summary: t.standard_quantitative,
          status: "待試運轉",
        }))
      : []),
  ];

  const hold_points = rp.construction_specs
    .filter((s) => s.is_hold_point)
    .map((s, i) => ({
      id: i + 1,
      project_id: draft.project_id,
      supervision_plan_id: supPlanId,
      work_item_name: s.work_item_name,
      phase: s.phase,
      check_item: s.check_item,
      standard_quantitative: `${s.standard_quantitative}（容許誤差：${s.tolerance}）`,
      check_timing: s.check_timing,
    }));

  const checklist_templates = workNames.map((w, i) => ({
    id: i + 1,
    project_id: draft.project_id,
    supervision_plan_id: supPlanId,
    work_item_name: w,
    items_json: rp.construction_specs
      .filter((s) => s.work_item_name === w)
      .map((s) => ({
        phase: s.phase,
        check_item: s.is_hold_point ? `＊${s.check_item}` : s.check_item,
        standard_quantitative: s.standard_quantitative,
        tolerance: s.tolerance,
      })),
    version_no: draft.version_no,
  }));

  const registers: ProjectControlRegistersResponse = {
    supervision_plan: {
      id: supPlanId,
      project_id: draft.project_id,
      plan_draft_id: draft.id,
      version_no: draft.version_no,
      approved_by: approvedBy,
      approved_at: now,
    },
    plan_submissions,
    material_submissions,
    inspection_tests,
    hold_points,
    checklist_templates,
  };
  localStorage.setItem(STORAGE_REGISTERS_KEY, JSON.stringify(registers));

  return {
    draft_id: draft.id,
    draft_status: "已核定",
    supervision_plan_id: supPlanId,
    version_no: draft.version_no,
    approved_by: approvedBy,
    approved_at: now,
    qa_report_id: draft.id,
    qa_warning_count: qa.warning_count,
    synced_counts: {
      plan_submissions: plan_submissions.length,
      material_submissions: material_submissions.length,
      inspection_tests: inspection_tests.length,
      hold_points: hold_points.length,
      checklist_templates: checklist_templates.length,
    },
    registers,
  };
}
