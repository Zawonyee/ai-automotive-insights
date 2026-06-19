import { useEffect, useState } from "react";
import {
  BarChart3,
  BookOpenCheck,
  Check,
  ChevronRight,
  CirclePause,
  Database,
  Download,
  FileCheck2,
  FileText,
  Filter,
  Globe2,
  Network,
  PencilLine,
  Play,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import EChart from "./components/EChart";
import { evaluateRag, evaluateRagAnswer, fetchIngestionJobEvents, searchKnowledge } from "./api";
import { competitors as fallbackCompetitors, insights } from "./data";

const coverageOption = {
  color: ["#0f6a58", "#d89929", "#c85b48", "#5c8192", "#8b9d89"],
  tooltip: { trigger: "axis" },
  legend: { bottom: 0, textStyle: { color: "#766f64", fontSize: 11 } },
  grid: { left: 42, right: 18, top: 24, bottom: 42 },
  xAxis: { type: "category", data: ["智能驾驶", "座舱体验", "补能效率", "空间舒适", "售后服务"], axisLabel: { color: "#766f64", fontSize: 11 } },
  yAxis: { type: "value", max: 100, axisLabel: { color: "#918a80", fontSize: 10 }, splitLine: { lineStyle: { color: "#eee9df" } } },
  series: [
    { name: "Model Y", type: "bar", data: [88, 72, 92, 65, 72], barMaxWidth: 16 },
    { name: "小鹏 G6", type: "bar", data: [95, 85, 94, 72, 68], barMaxWidth: 16 },
    { name: "理想 L6", type: "bar", data: [78, 92, 72, 96, 88], barMaxWidth: 16 },
  ],
};

const trendOption = {
  color: ["#0f6a58", "#d89929"],
  tooltip: { trigger: "axis" },
  grid: { left: 42, right: 20, top: 24, bottom: 34 },
  xAxis: { type: "category", data: ["2022", "2023", "2024", "2025E", "2026E"], axisLabel: { color: "#766f64" } },
  yAxis: { type: "value", axisLabel: { color: "#918a80" }, splitLine: { lineStyle: { color: "#eee9df" } } },
  series: [
    { name: "市场规模", type: "line", smooth: true, data: [322, 387, 476, 568, 674], symbolSize: 7, areaStyle: { opacity: 0.06 } },
    { name: "智能驾驶渗透率", type: "line", smooth: true, data: [18, 27, 39, 55, 68], symbolSize: 7 },
  ],
};

const fallbackWorkflowNodes = [
  { name: "需求理解", status: "completed", elapsed: "8s", detail: "识别竞品范围与输出目标" },
  { name: "资料检索", status: "completed", elapsed: "1m 12s", detail: "知识库、汽车之家与网页检索" },
  { name: "竞品信息抽取", status: "running", elapsed: "42s", detail: "抽取价格、配置、卖点与短板" },
  { name: "多维对比分析", status: "pending", elapsed: "预计 1m 20s", detail: "按七个维度横向评分" },
  { name: "卖点痛点总结", status: "pending", elapsed: "预计 50s", detail: "识别差异化机会" },
  { name: "营销建议生成", status: "pending", elapsed: "预计 40s", detail: "生成定位与传播策略" },
  { name: "报告结构化输出", status: "pending", elapsed: "预计 30s", detail: "生成 Markdown 与 PDF" },
];

const statusText = {
  completed: "已完成",
  running: "运行中",
  pending: "等待中",
};

const dataSourceStatusText = {
  active: "已接入",
  planned: "规划中",
  manual: "人工导入",
};

const dataSourceCategoryText = {
  private_documents: "私有资料",
  vehicle_catalog: "车型配置",
  official_public_data: "官方公开数据",
  brand_owned_media: "品牌官网",
  market_research: "行业统计",
  user_voice: "用户口碑",
  web_search: "网络搜索",
};

const defaultRagEvaluationJson = JSON.stringify(
  {
    retrieval_limit: 5,
    min_recall_threshold: 0.8,
    min_context_relevance: 0.2,
    cases: [
      {
        query: "新能源 SUV 竞品分析看什么",
        expected_terms: ["智能驾驶", "补能效率"],
      },
    ],
  },
  null,
  2,
);

const defaultAnswerEvaluationJson = JSON.stringify(
  {
    query: "新能源 SUV 竞品分析看什么",
    answer: "新能源 SUV 竞品分析应该重点关注智能驾驶和补能效率。",
    contexts: [
      "智能驾驶能力和补能效率是新能源 SUV 竞品分析中的核心证据。",
    ],
    expected_terms: ["智能驾驶", "补能效率"],
    min_faithfulness: 0.75,
    min_answer_relevance: 0.2,
    use_llm_judge: false,
    judge_model: "gpt-4o-mini",
  },
  null,
  2,
);

function PageIntro({ eyebrow, title, description, action }) {
  return (
    <div className="page-intro">
      <div><span className="section-kicker">{eyebrow}</span><h2>{title}</h2><p>{description}</p></div>
      {action}
    </div>
  );
}

function KnowledgePage({ notify, onUpload, onRetryJob, retryingJobIds = new Set(), dataSources = [], ingestionJobs = [] }) {
  const [query, setQuery] = useState("");
  const [ragQuery, setRagQuery] = useState("智能驾驶体验");
  const [retrievalHits, setRetrievalHits] = useState([]);
  const [isRetrieving, setIsRetrieving] = useState(false);
  const [evaluationJson, setEvaluationJson] = useState(defaultRagEvaluationJson);
  const [evaluationResult, setEvaluationResult] = useState(null);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [answerEvaluationJson, setAnswerEvaluationJson] = useState(defaultAnswerEvaluationJson);
  const [answerEvaluationResult, setAnswerEvaluationResult] = useState(null);
  const [isAnswerEvaluating, setIsAnswerEvaluating] = useState(false);
  const [jobEventsById, setJobEventsById] = useState({});
  const visibleJobIds = ingestionJobs.slice(0, 5).map((job) => job.id).join("|");
  const sourceSummary = dataSources.reduce(
    (acc, source) => {
      acc[source.integration_status] = (acc[source.integration_status] ?? 0) + 1;
      return acc;
    },
    { active: 0, planned: 0, manual: 0 },
  );
  const docs = [
    ["2025 新能源汽车行业趋势报告.pdf", "PDF", "已入库", "128 个分块", "98%"],
    ["中型 SUV 竞品配置表.xlsx", "Excel", "已入库", "56 个分块", "96%"],
    ["用户访谈洞察汇总.docx", "Word", "处理中", "32 / 48 个分块", "—"],
    ["汽车之家车型配置链接", "网页", "已入库", "84 个分块", "92%"],
    ["品牌营销卖点草案.txt", "文本", "待审核", "18 个分块", "88%"],
  ].filter((row) => row[0].toLowerCase().includes(query.toLowerCase()));
  useEffect(() => {
    let ignore = false;
    const jobIds = visibleJobIds ? visibleJobIds.split("|") : [];
    if (!jobIds.length) {
      setJobEventsById({});
      return undefined;
    }

    async function loadJobEvents() {
      const entries = await Promise.all(
        jobIds.map(async (jobId) => {
          try {
            return [jobId, await fetchIngestionJobEvents(jobId, 8)];
          } catch {
            return [jobId, []];
          }
        }),
      );
      if (!ignore) setJobEventsById(Object.fromEntries(entries));
    }

    loadJobEvents();
    return () => {
      ignore = true;
    };
  }, [visibleJobIds]);

  const handleRetrieval = async () => {
    const normalizedQuery = ragQuery.trim();
    if (normalizedQuery.length < 2) {
      notify("请输入至少 2 个字符的检索问题");
      return;
    }
    setIsRetrieving(true);
    try {
      const response = await searchKnowledge(normalizedQuery, 5);
      setRetrievalHits(response.hits);
      notify(`已召回 ${response.hits.length} 条 RAG 证据`);
    } catch {
      setRetrievalHits([]);
      notify("检索接口暂不可用，请确认 FastAPI 服务已启动");
    } finally {
      setIsRetrieving(false);
    }
  };

  const handleRagEvaluation = async () => {
    let payload;
    try {
      payload = JSON.parse(evaluationJson);
    } catch {
      notify("评测 JSON 格式不正确，请检查逗号和引号");
      return;
    }
    if (!Array.isArray(payload.cases) || payload.cases.length === 0) {
      notify("至少需要 1 条评测 case");
      return;
    }
    setIsEvaluating(true);
    try {
      const response = await evaluateRag(payload);
      setEvaluationResult(response);
      notify(`RAG 评测完成：通过率 ${(response.summary.pass_rate * 100).toFixed(0)}%`);
    } catch {
      setEvaluationResult(null);
      notify("评测接口暂不可用，请确认已登录且 FastAPI 服务已启动");
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleAnswerEvaluation = async () => {
    let payload;
    try {
      payload = JSON.parse(answerEvaluationJson);
    } catch {
      notify("答案评测 JSON 格式不正确，请检查逗号和引号");
      return;
    }
    if (!payload.query || !payload.answer || !Array.isArray(payload.contexts) || payload.contexts.length === 0) {
      notify("答案评测需要 query、answer 和至少 1 条 contexts");
      return;
    }
    setIsAnswerEvaluating(true);
    try {
      const response = await evaluateRagAnswer(payload);
      setAnswerEvaluationResult(response);
      notify(`答案评测完成：Faithfulness ${(response.metrics.faithfulness * 100).toFixed(0)}%`);
    } catch {
      setAnswerEvaluationResult(null);
      notify("答案评测接口暂不可用，请确认已登录且 FastAPI 服务已启动");
    } finally {
      setIsAnswerEvaluating(false);
    }
  };

  return (
    <div className="page-stack">
      <PageIntro eyebrow="KNOWLEDGE HUB" title="资料舱" description="统一管理分析证据，追踪解析、清洗、分块、向量化与入库状态。" action={<button className="button primary" onClick={onUpload}><UploadCloud size={16} />上传资料</button>} />
      <div className="metric-row">
        {[["已入库资料", "78", "本周 +12"], ["知识分块", "3,842", "BGE Embedding"], ["来源覆盖", "6 类", "PDF / Word / Excel / Web"], ["检索命中率", "92.4%", "较上周 +4.8%"]].map(([label, value, hint]) => <div className="metric-block" key={label}><span>{label}</span><strong>{value}</strong><small>{hint}</small></div>)}
      </div>
      <section className="surface data-source-panel">
        <div className="panel-title">
          <div><span className="section-kicker">SOURCE RADAR</span><h3>多数据源接入地图</h3></div>
          <span className="status-label running">{sourceSummary.active} 个已接入</span>
        </div>
        <div className="data-source-grid">
          {dataSources.map((source) => (
            <article className="data-source-card" key={source.id}>
              <div className="data-source-head">
                <span><Database size={15} /></span>
                <div>
                  <strong>{source.name}</strong>
                  <small>{dataSourceCategoryText[source.category] ?? source.category}</small>
                </div>
                <em className={source.integration_status}>{dataSourceStatusText[source.integration_status] ?? source.integration_status}</em>
              </div>
              <p>{source.rag_role}</p>
              <dl>
                <div><dt>接入方式</dt><dd>{source.access_method}</dd></div>
                <div><dt>更新频率</dt><dd>{source.freshness}</dd></div>
                <div><dt>可信度</dt><dd>{source.reliability}%</dd></div>
              </dl>
              <small className="risk-note">{source.risk_note}</small>
            </article>
          ))}
        </div>
      </section>
      <section className="surface retrieval-panel">
        <div className="panel-title">
          <div><span className="section-kicker">RAG RETRIEVAL</span><h3>本地知识库检索预览</h3></div>
          <span className="status-label">{retrievalHits.length ? `${retrievalHits.length} 条命中` : "等待检索"}</span>
        </div>
        <div className="retrieval-search">
          <label className="search-field wide"><Search size={15} /><input value={ragQuery} onChange={(event) => setRagQuery(event.target.value)} placeholder="输入要检索的竞品问题，例如：智能驾驶体验" /></label>
          <button className="button primary" disabled={isRetrieving} onClick={handleRetrieval}><Search size={15} />{isRetrieving ? "检索中" : "召回证据"}</button>
        </div>
        <div className="retrieval-results">
          {retrievalHits.length ? retrievalHits.map((hit) => (
            <article key={hit.chunk_id}>
              <div><strong>{hit.filename}</strong><em>score {hit.score}</em></div>
              <p>{hit.snippet}</p>
              <small>chunk #{hit.chunk_index} · {hit.document_id.slice(0, 8)}</small>
            </article>
          )) : (
            <div className="retrieval-empty">
              <Database size={18} />
              <span>点击“召回证据”后，这里会显示命中的文档片段、分数和来源。</span>
            </div>
          )}
        </div>
      </section>
      <section className="surface rag-evaluation-panel">
        <div className="panel-title">
          <div><span className="section-kicker">RAG EVALUATION</span><h3>检索评测实验室</h3></div>
          <span className={`status-label ${evaluationResult?.summary?.pass_rate >= 0.8 ? "" : "running"}`}>
            {evaluationResult ? `通过率 ${(evaluationResult.summary.pass_rate * 100).toFixed(0)}%` : "待评测"}
          </span>
        </div>
        <div className="rag-evaluation-grid">
          <div className="evaluation-editor">
            <label>
              <span>黄金样本 JSON</span>
              <textarea value={evaluationJson} onChange={(event) => setEvaluationJson(event.target.value)} spellCheck="false" />
            </label>
            <div className="evaluation-actions">
              <button className="button primary" disabled={isEvaluating} onClick={handleRagEvaluation}>
                <BarChart3 size={15} />{isEvaluating ? "评测中" : "运行评测"}
              </button>
              <button className="button secondary" onClick={() => setEvaluationJson(defaultRagEvaluationJson)}>
                <RefreshCw size={15} />恢复样例
              </button>
            </div>
          </div>
          <div className="evaluation-result">
            {evaluationResult ? (
              <>
                <div className="evaluation-score-grid">
                  {[
                    ["Hit Rate", evaluationResult.summary.average_hit_rate],
                    ["Precision@K", evaluationResult.summary.average_precision_at_k],
                    ["Recall@K", evaluationResult.summary.average_recall_at_k],
                    ["MRR@K", evaluationResult.summary.average_mrr_at_k],
                    ["相关性", evaluationResult.summary.average_context_relevance],
                    ["覆盖率", evaluationResult.summary.average_context_coverage],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <span>{label}</span>
                      <strong>{(Number(value) * 100).toFixed(0)}%</strong>
                    </div>
                  ))}
                </div>
                <div className="evaluation-case-list">
                  {evaluationResult.cases.map((item, index) => (
                    <article className={item.passed ? "passed" : "failed"} key={`${item.query}-${index}`}>
                      <div>
                        <strong>{item.query}</strong>
                        <em>{item.passed ? "PASS" : "FAIL"}</em>
                      </div>
                      <p>命中术语：{item.matched_expected_terms.length ? item.matched_expected_terms.join("、") : "暂无"}</p>
                      <small>召回 chunk：{item.retrieved_chunk_ids.slice(0, 3).map((id) => id.slice(0, 8)).join(" / ") || "无"}</small>
                      {!!item.notes.length && <small>{item.notes[0]}</small>}
                    </article>
                  ))}
                </div>
              </>
            ) : (
              <div className="evaluation-empty">
                <ShieldCheck size={20} />
                <span>运行后会展示 Hit Rate、Precision@K、Recall@K、MRR 与上下文覆盖率。这个面板用于证明 RAG 不是“感觉可用”，而是可量化回归。</span>
              </div>
            )}
          </div>
        </div>
        <div className="answer-evaluation-divider">
          <span>ANSWER FAITHFULNESS</span>
          <p>检索命中不代表答案可信，这里检查生成答案是否被上下文支撑。</p>
        </div>
        <div className="rag-evaluation-grid answer-evaluation-grid">
          <div className="evaluation-editor">
            <label>
              <span>答案评测 JSON</span>
              <textarea value={answerEvaluationJson} onChange={(event) => setAnswerEvaluationJson(event.target.value)} spellCheck="false" />
            </label>
            <div className="evaluation-actions">
              <button className="button primary" disabled={isAnswerEvaluating} onClick={handleAnswerEvaluation}>
                <ShieldCheck size={15} />{isAnswerEvaluating ? "评测中" : "评估答案"}
              </button>
              <button className="button secondary" onClick={() => setAnswerEvaluationJson(defaultAnswerEvaluationJson)}>
                <RefreshCw size={15} />恢复样例
              </button>
            </div>
          </div>
          <div className="evaluation-result">
            {answerEvaluationResult ? (
              <>
                <div className="evaluation-score-grid">
                  {[
                    ["Faithfulness", answerEvaluationResult.metrics.faithfulness],
                    ["相关性", answerEvaluationResult.metrics.answer_relevance],
                    ["Grounding", answerEvaluationResult.metrics.token_grounding],
                    ["术语覆盖", answerEvaluationResult.metrics.expected_term_coverage],
                    ["术语支撑", answerEvaluationResult.metrics.grounded_expected_term_rate],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <span>{label}</span>
                      <strong>{(Number(value) * 100).toFixed(0)}%</strong>
                    </div>
                  ))}
                </div>
                <div className="evaluation-case-list">
                  <article className={answerEvaluationResult.passed ? "passed" : "failed"}>
                    <div>
                      <strong>{answerEvaluationResult.query}</strong>
                      <em>{answerEvaluationResult.passed ? "PASS" : "FAIL"}</em>
                    </div>
                    <p>覆盖术语：{answerEvaluationResult.matched_expected_terms.length ? answerEvaluationResult.matched_expected_terms.join("、") : "暂无"}</p>
                    <p>缺失术语：{answerEvaluationResult.missing_expected_terms.length ? answerEvaluationResult.missing_expected_terms.join("、") : "无"}</p>
                    <p>未支撑术语：{answerEvaluationResult.unsupported_expected_terms.length ? answerEvaluationResult.unsupported_expected_terms.join("、") : "无"}</p>
                    {answerEvaluationResult.llm_judge && (
                      <p>
                        LLM Judge：
                        {answerEvaluationResult.llm_judge.available
                          ? answerEvaluationResult.llm_judge.rationale
                          : answerEvaluationResult.llm_judge.error}
                      </p>
                    )}
                    {!!answerEvaluationResult.notes.length && <small>{answerEvaluationResult.notes[0]}</small>}
                  </article>
                </div>
              </>
            ) : (
              <div className="evaluation-empty">
                <ShieldCheck size={20} />
                <span>输入问题、答案和检索上下文后，可检查答案相关性、证据支撑率和未支撑术语，用来解释 RAG 幻觉评测。</span>
              </div>
            )}
          </div>
        </div>
      </section>
      {!!ingestionJobs.length && (
        <section className="surface job-panel">
          <div className="panel-title">
            <div><span className="section-kicker">ASYNC INGESTION</span><h3>异步解析任务</h3></div>
            <span className="status-label running">{ingestionJobs.filter((job) => !["completed", "failed"].includes(job.status)).length} 个处理中</span>
          </div>
          <div className="job-list">
            {ingestionJobs.slice(0, 5).map((job) => (
              <article className={job.status} key={job.id}>
                <div>
                  <strong>{(job.filenames ?? []).join("、") || `任务 ${job.id.slice(0, 8)}`}</strong>
                  <em>{job.status}</em>
                </div>
                <span className="progress-track"><span style={{ width: `${Math.round(((job.processed_files ?? 0) / Math.max(job.total_files || 1, 1)) * 100)}%` }} /></span>
                <small>{job.processed_files ?? 0}/{job.total_files} 个文件 · job {job.id.slice(0, 8)}</small>
                {job.error_message && <p>{job.error_message}</p>}
                {!!job.file_details?.length && (
                  <ul className="job-file-list">
                    {job.file_details.map((file) => (
                      <li className={file.status} key={file.id}>
                        <span>{file.filename}</span>
                        <em>{file.status}</em>
                        {file.error_message && <small>{file.error_message}</small>}
                      </li>
                    ))}
                  </ul>
                )}
                {job.status === "failed" && (
                  <button
                    className="mini-action"
                    disabled={retryingJobIds.has(job.id)}
                    type="button"
                    onClick={() => onRetryJob?.(job.id)}
                  >
                    <RefreshCw size={14} />{retryingJobIds.has(job.id) ? "重试中" : "重试失败文件"}
                  </button>
                )}
                {!!jobEventsById[job.id]?.length && (
                  <ol className="job-event-list">
                    {jobEventsById[job.id].slice(-5).map((event) => (
                      <li className={event.level} key={event.id}>
                        <time>{event.created_at.slice(11, 19)}</time>
                        <span>{event.message}</span>
                        {event.filename && <small>{event.filename}</small>}
                      </li>
                    ))}
                  </ol>
                )}
              </article>
            ))}
          </div>
        </section>
      )}
      <section className="surface page-panel">
        <div className="panel-toolbar">
          <label className="search-field wide"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索文件名或来源" /></label>
          <button className="icon-button" onClick={() => notify("已按入库状态筛选")}><Filter size={15} />状态筛选</button>
          <button className="icon-button" onClick={() => notify("网页链接录入面板已打开")}><Globe2 size={15} />添加网页链接</button>
        </div>
        <div className="document-list">
          {docs.map((row, index) => (
            <button key={row[0]} onClick={() => notify(`已打开：${row[0]}`)}>
              <span className={`doc-symbol tone-${index}`}><FileText size={18} /></span>
              <span className="doc-main"><strong>{row[0]}</strong><small>{row[1]} · 更新于今天 10:{32 + index}</small></span>
              <span className={`status-label ${row[2] === "处理中" ? "running" : ""}`}>{row[2]}</span>
              <span>{row[3]}</span><span>{row[4]}</span><ChevronRight size={16} />
            </button>
          ))}
        </div>
      </section>
      <section className="surface pipeline-panel">
        <div className="panel-title"><div><span className="section-kicker">INGESTION PIPELINE</span><h3>文档处理流水线</h3></div><span className="status-label running">1 个任务运行中</span></div>
        <div className="pipeline-steps">{["文档解析", "文本清洗", "语义分块", "向量化", "知识库入库"].map((step, index) => <div className={index < 3 ? "done" : index === 3 ? "active" : ""} key={step}><span>{index < 3 ? <Check size={15} /> : index + 1}</span><strong>{step}</strong><small>{index < 3 ? "已完成" : index === 3 ? "处理中 67%" : "等待中"}</small></div>)}</div>
      </section>
    </div>
  );
}

function WorkflowPage({ notify, workflowNodes }) {
  const nodes = workflowNodes.length ? workflowNodes : fallbackWorkflowNodes;
  const [selected, setSelected] = useState(2);
  const [paused, setPaused] = useState(false);
  const selectedNode = nodes[Math.min(selected, nodes.length - 1)];
  return (
    <div className="page-stack">
      <PageIntro eyebrow="AGENT WORKFLOW" title="Agent 工作流" description="观察每个 LangGraph 节点的输入、工具调用、结构化输出与运行状态。" action={<div className="action-row"><button className="button secondary" onClick={() => setPaused(!paused)}>{paused ? <Play size={16} /> : <CirclePause size={16} />}{paused ? "继续运行" : "暂停运行"}</button><button className="button primary" onClick={() => notify("已创建新的工作流运行")}><Play size={16} />重新运行</button></div>} />
      <div className="workflow-layout">
        <section className="surface workflow-canvas">
          <div className="panel-title"><div><span className="section-kicker">LANGGRAPH CANVAS</span><h3>竞品分析流程</h3></div><span className="status-label running">{paused ? "已暂停" : "运行中 · 02:37"}</span></div>
          <div className="workflow-track">
            {nodes.map((node, index) => <button className={`${node.status === "completed" ? "complete" : node.status === "running" ? "running" : ""} ${selected === index ? "selected" : ""}`} key={node.name} onClick={() => setSelected(index)}><span className="node-number">{node.status === "completed" ? <Check size={15} /> : index + 1}</span><span><strong>{node.name}</strong><small>{node.detail}</small></span><em>{statusText[node.status] ?? node.status}<br />{node.elapsed}</em></button>)}
          </div>
        </section>
        <aside className="surface node-inspector">
          <div className="panel-title"><div><span className="section-kicker">NODE INSPECTOR</span><h3>{selectedNode.name}</h3></div><Network size={18} /></div>
          <dl><div><dt>节点状态</dt><dd>{statusText[selectedNode.status] ?? selectedNode.status}</dd></div><div><dt>运行时长</dt><dd>{selectedNode.elapsed}</dd></div><div><dt>重试次数</dt><dd>0 / 3</dd></div><div><dt>置信度</dt><dd>0.92</dd></div></dl>
          <div className="code-block"><span>INPUT</span><pre>{`{\n  "scope": "新能源中型 SUV",\n  "dimensions": ["价格", "配置", "智驾"],\n  "sources": ["knowledge_base", "web"]\n}`}</pre></div>
          <div className="tool-call-list"><strong>工具调用</strong>{["Knowledge Retrieval", "汽车之家车型搜索", "Tavily Search", "Schema Extractor"].map((tool, index) => <div key={tool}><span>{tool}</span><em>{index < 2 ? "成功" : index === 2 ? "运行中" : "等待"}</em></div>)}</div>
          <button className="button secondary full" onClick={() => notify("已在 LangSmith 中打开当前节点 trace")}><RefreshCw size={15} />查看完整 Trace</button>
        </aside>
      </div>
    </div>
  );
}

function MatrixPage({ notify, competitors }) {
  const rows = competitors.length ? competitors : fallbackCompetitors;
  return (
    <div className="page-stack">
      <PageIntro eyebrow="COMPETITOR MATRIX" title="竞品矩阵" description="将非结构化资料抽取为统一 Schema，支持多竞品横向对比和导出。" action={<div className="action-row"><button className="button secondary" onClick={() => notify("筛选面板已打开")}><Filter size={16} />筛选维度</button><button className="button primary" onClick={() => notify("已添加空白竞品列")}><Plus size={16} />添加竞品</button></div>} />
      <section className="surface comparison-board">
        <div className="comparison-head"><div className="dimension-cell">对比维度</div>{rows.map((item) => <div key={item.name}><span className={`car-badge ${item.badgeTone ?? "ink"}`}>{item.badge ?? item.brand.slice(0, 1)}</span><strong>{item.name}</strong><small>{item.price} 万元</small></div>)}</div>
        {[["产品定位", ...rows.map((item) => item.audience)], ["动力与续航", ...rows.map((item) => `${item.power} · ${item.range}`)], ["智能驾驶", ...rows.map((item) => item.drive)], ["智能座舱", ...rows.map((item) => item.cockpit)], ["核心优势", ...rows.map((item) => item.advantage)], ["主要短板", ...rows.map((item) => item.weakness)]].map((row) => <div className="comparison-row" key={row[0]}><div className="dimension-cell">{row[0]}</div>{row.slice(1).map((cell, index) => <div key={`${row[0]}-${index}`}>{cell}</div>)}</div>)}
      </section>
      <div className="schema-note"><Database size={18} /><div><strong>结构化抽取 Schema</strong><p>产品定位、价格策略、核心功能、目标用户、优势、劣势与证据来源均保留为可追溯字段。</p></div><button className="text-action" onClick={() => notify("Schema JSON 已复制")}>查看 JSON <ChevronRight size={14} /></button></div>
    </div>
  );
}

function InsightsPage({ notify }) {
  return (
    <div className="page-stack">
      <PageIntro eyebrow="DECISION INSIGHTS" title="洞察看板" description="把竞品数据转化为机会判断、市场趋势与下一步产品动作。" action={<button className="button primary" onClick={() => notify("正在重新生成 AI 洞察")}><Sparkles size={16} />刷新 AI 洞察</button>} />
      <div className="insight-hero-grid">
        {insights.map((item, index) => <article className="insight-feature" key={item.title}><span>0{index + 1}</span><em>{item.level}</em><h3>{item.title}</h3><p>{item.detail}</p><button onClick={() => notify(`已将“${item.title}”加入报告`)}>加入报告 <ChevronRight size={14} /></button></article>)}
      </div>
      <div className="analytics-grid">
        <section className="surface analytics-chart"><div className="panel-title"><div><span className="section-kicker">CAPABILITY COVERAGE</span><h3>竞品核心能力覆盖</h3></div><BarChart3 size={18} /></div><EChart option={coverageOption} height={340} /></section>
        <section className="surface analytics-chart"><div className="panel-title"><div><span className="section-kicker">MARKET TREND</span><h3>市场规模与智驾渗透趋势</h3></div><Sparkles size={18} /></div><EChart option={trendOption} height={340} /></section>
      </div>
      <section className="surface action-plan"><div className="panel-title"><div><span className="section-kicker">RECOMMENDED ACTIONS</span><h3>建议优先级</h3></div></div>{[["P0", "打造可感知的智驾差异化场景", "聚焦城市通勤、泊车与高速接管率三项用户可直接感知指标。"], ["P1", "补齐 800V 快充传播证据", "用真实补能时间与跨城场景建立认知，而非仅强调技术参数。"], ["P2", "整合座舱跨设备生态", "围绕手机、家庭与办公设备建立连续体验。"]].map(([level, title, text]) => <div key={level}><b>{level}</b><span><strong>{title}</strong><small>{text}</small></span><button onClick={() => notify("行动项已加入报告")}><Plus size={15} /></button></div>)}</section>
    </div>
  );
}

function ReportPage({ notify, competitors }) {
  const [section, setSection] = useState(0);
  const rows = competitors.length ? competitors : fallbackCompetitors;
  const sections = ["行业背景", "竞品概览", "功能对比", "用户痛点", "差异化机会", "营销建议", "风险与行动"];
  return (
    <div className="page-stack">
      <PageIntro eyebrow="REPORT STUDIO" title="报告中心" description="基于分析证据编辑、审核并导出决策报告。" action={<div className="action-row"><button className="button secondary" onClick={() => notify("报告已保存为草稿")}><FileCheck2 size={16} />保存草稿</button><button className="button primary" onClick={() => notify("正在生成 PDF 报告")}><Download size={16} />导出报告</button></div>} />
      <div className="report-layout">
        <aside className="surface report-outline"><div className="panel-title"><h3>报告大纲</h3><span>7 / 7</span></div>{sections.map((item, index) => <button className={section === index ? "active" : ""} key={item} onClick={() => setSection(index)}><span>0{index + 1}</span><strong>{item}</strong><Check size={14} /></button>)}</aside>
        <article className="surface report-paper">
          <div className="report-paper-head"><span>0{section + 1} · {sections[section]}</span><button onClick={() => notify("编辑模式已开启")}><PencilLine size={15} />编辑</button></div>
          <h2>{section === 0 ? "新能源中型 SUV 进入体验驱动的价值竞争阶段" : `${sections[section]}：从竞品证据到可执行决策`}</h2>
          <p className="report-lead">2025 年，新能源中型 SUV 的竞争重心从参数堆叠转向智能驾驶、补能体验与家庭场景。头部产品正在通过清晰的能力标签争夺用户心智。</p>
          <div className="report-callout"><Sparkles size={18} /><div><strong>关键洞察</strong><p>智驾功能的配置覆盖率已较高，但用户对稳定性和可解释性的满意度仍低，存在体验差异化机会。</p></div></div>
          <h3>主要竞品格局</h3>
          <div className="report-table">{rows.slice(0, 4).map((item) => <div key={item.name}><strong>{item.name}</strong><span>{item.audience}</span><span>{item.advantage}</span></div>)}</div>
          <div className="report-recommendation"><ShieldCheck size={20} /><div><strong>战略启示</strong><p>建议围绕“可信赖的全场景智驾 + 高效补能 + 家庭空间”构建产品价值主线，并用真实任务完成率建立传播证据。</p></div></div>
        </article>
        <aside className="surface evidence-panel"><div className="panel-title"><div><span className="section-kicker">EVIDENCE</span><h3>证据与审阅</h3></div></div>{["2025 新能源行业报告", "汽车之家车型配置", "用户访谈洞察汇总", "品牌发布会资料"].map((item, index) => <button key={item} onClick={() => notify(`已定位证据：${item}`)}><BookOpenCheck size={16} /><span><strong>{item}</strong><small>可靠度 {98 - index * 3}%</small></span><ChevronRight size={14} /></button>)}<div className="approval-box"><strong>审阅状态</strong><p>内容审阅中 · 2 位审批人</p><button onClick={() => notify("报告已提交审批")}><Send size={14} />提交审批</button></div></aside>
      </div>
    </div>
  );
}

export default function WorkspacePage({ activeNav, notify, onUpload, onRetryJob, retryingJobIds = new Set(), competitors = [], workflowNodes = [], dataSources = [], ingestionJobs = [] }) {
  if (activeNav === "资料舱") return <KnowledgePage notify={notify} onUpload={onUpload} onRetryJob={onRetryJob} retryingJobIds={retryingJobIds} dataSources={dataSources} ingestionJobs={ingestionJobs} />;
  if (activeNav === "Agent 工作流") return <WorkflowPage notify={notify} workflowNodes={workflowNodes} />;
  if (activeNav === "竞品矩阵") return <MatrixPage notify={notify} competitors={competitors} />;
  if (activeNav === "洞察看板") return <InsightsPage notify={notify} />;
  if (activeNav === "报告中心") return <ReportPage notify={notify} competitors={competitors} />;
  return null;
}
