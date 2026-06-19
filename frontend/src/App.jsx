import { useEffect, useMemo, useRef, useState } from "react";
import {
  BarChart3,
  Bot,
  Boxes,
  BrainCircuit,
  Check,
  ChevronDown,
  ChevronRight,
  CirclePlus,
  Download,
  FileBarChart,
  FileText,
  Filter,
  FolderOpen,
  Gauge,
  Grid2X2,
  Link2,
  Menu,
  MoreHorizontal,
  Network,
  PanelLeftClose,
  Search,
  Share2,
  SlidersHorizontal,
  Sparkles,
  Star,
  TableProperties,
  UploadCloud,
  UserRound,
  X,
} from "lucide-react";
import EChart from "./components/EChart";
import {
  clearAuthSession,
  fetchCompetitors,
  fetchCurrentProject,
  fetchDataSources,
  fetchIngestionJob,
  fetchIngestionJobs,
  fetchMe,
  fetchWorkflowNodes,
  loginUser,
  readAuthSession,
  registerUser,
  retryFailedIngestionJob,
  runAnalysis,
  saveAuthSession,
  uploadFilesAsync,
} from "./api";
import { competitors as initialCompetitors, fallbackDataSources, insights } from "./data";
import WorkspacePage from "./WorkspacePages";

const navItems = [
  { label: "项目总览", icon: Grid2X2 },
  { label: "资料舱", icon: FolderOpen },
  { label: "Agent 工作流", icon: Network },
  { label: "竞品矩阵", icon: TableProperties },
  { label: "洞察看板", icon: Gauge },
  { label: "报告中心", icon: FileBarChart },
];

const sourceToneByCategory = {
  private_documents: "pdf",
  vehicle_catalog: "excel",
  official_public_data: "word",
  brand_owned_media: "web",
  market_research: "excel",
  user_voice: "web",
  web_search: "web",
};

const sourceStatusText = {
  active: "已接入",
  planned: "规划中",
  manual: "人工导入",
};

const pageMeta = {
  项目总览: ["PROJECT OVERVIEW · 项目总览", "新能源中型 SUV 竞品分析", "全面分析主流新能源中型 SUV 的产品定位、核心能力与市场机会，辅助产品策略与投资决策。"],
  资料舱: ["KNOWLEDGE HUB · 资料舱", "分析证据与知识库", "管理行业报告、竞品配置、用户洞察与网页证据，建立可追溯的分析知识底座。"],
  "Agent 工作流": ["AGENT WORKFLOW · 工作流", "LangGraph 分析运行台", "观察检索、抽取、对比、洞察与报告生成节点的实时运行状态。"],
  竞品矩阵: ["COMPETITOR MATRIX · 竞品矩阵", "结构化竞品对比", "将非结构化资料转换为统一字段，支持多竞品、多维度横向比较。"],
  洞察看板: ["DECISION INSIGHTS · 洞察看板", "市场机会与决策洞察", "从竞品能力、价格和用户痛点中识别差异化机会与行动优先级。"],
  报告中心: ["REPORT STUDIO · 报告中心", "AI 竞品分析报告", "基于可追溯证据编辑、审核并导出 Markdown 与 PDF 决策报告。"],
};

const radarOption = {
  color: ["#0f6a58", "#e29a25", "#cb5544", "#4c7893", "#7b9380"],
  tooltip: { trigger: "item" },
  legend: {
    bottom: 0,
    itemWidth: 8,
    itemHeight: 8,
    textStyle: { color: "#766f64", fontSize: 12 },
  },
  radar: {
    center: ["50%", "43%"],
    radius: "58%",
    splitNumber: 4,
    axisName: { color: "#5e594f", fontSize: 12 },
    splitArea: { areaStyle: { color: ["#fbfaf7", "#f6f2ea"] } },
    splitLine: { lineStyle: { color: "#d9d3c8" } },
    axisLine: { lineStyle: { color: "#d3cdc1" } },
    indicator: [
      { name: "智能驾驶", max: 100 },
      { name: "座舱体验", max: 100 },
      { name: "补能效率", max: 100 },
      { name: "空间舒适", max: 100 },
      { name: "性价比", max: 100 },
      { name: "安全可靠", max: 100 },
    ],
  },
  series: [
    {
      type: "radar",
      symbolSize: 3,
      lineStyle: { width: 1.5 },
      areaStyle: { opacity: 0.04 },
      data: [
        { value: [88, 72, 92, 65, 72, 80], name: "Model Y" },
        { value: [72, 82, 68, 88, 90, 83], name: "唐 DM-i" },
        { value: [83, 88, 76, 85, 63, 84], name: "蔚来 ES6" },
        { value: [95, 85, 94, 72, 86, 78], name: "小鹏 G6" },
        { value: [78, 92, 72, 96, 82, 86], name: "理想 L6" },
      ],
    },
  ],
};

const barOption = {
  color: ["#0f6a58", "#df9b27", "#4f7f95", "#c95944", "#8ea08f"],
  grid: { left: 76, right: 14, top: 8, bottom: 8 },
  xAxis: {
    type: "value",
    max: 100,
    axisLabel: { color: "#8a8377", fontSize: 11, formatter: "{value}%" },
    splitLine: { lineStyle: { color: "#ede8df" } },
  },
  yAxis: {
    type: "category",
    data: ["售后服务", "安全品质", "空间舒适", "补能效率", "座舱体验", "三电系统", "智能驾驶"],
    axisLabel: { color: "#645f56", fontSize: 11 },
    axisLine: { show: false },
    axisTick: { show: false },
  },
  series: [
    {
      type: "bar",
      barWidth: 5,
      data: [72, 78, 92, 86, 88, 84, 94],
      itemStyle: { borderRadius: 4 },
    },
    {
      type: "bar",
      barWidth: 5,
      data: [80, 86, 88, 68, 82, 90, 72],
      itemStyle: { borderRadius: 4 },
    },
  ],
};

const donutOption = {
  color: ["#0f6a58", "#4e9b8f", "#df9b27", "#cf5a45", "#7195a0"],
  tooltip: { trigger: "item" },
  legend: {
    bottom: 2,
    left: "center",
    itemWidth: 7,
    itemHeight: 7,
    textStyle: { color: "#766f64", fontSize: 11 },
  },
  graphic: [
    {
      type: "text",
      left: "center",
      top: "36%",
      style: { text: "平均售价", fill: "#8b8378", fontSize: 12, textAlign: "center" },
    },
    {
      type: "text",
      left: "center",
      top: "44%",
      style: { text: "26.71 万", fill: "#252a2d", fontSize: 20, fontWeight: 700, textAlign: "center" },
    },
  ],
  series: [
    {
      type: "pie",
      radius: ["48%", "70%"],
      center: ["50%", "42%"],
      label: { show: false },
      data: [
        { value: 12, name: "20 万以下" },
        { value: 28, name: "20–25 万" },
        { value: 32, name: "25–30 万" },
        { value: 20, name: "30–35 万" },
        { value: 8, name: "35 万以上" },
      ],
    },
  ],
};

function AuthPanel({
  authError,
  authForm,
  authMode,
  isAuthenticating,
  onClose,
  onFormChange,
  onModeChange,
  onSubmit,
}) {
  const isRegister = authMode === "register";

  return (
    <div className="auth-overlay" role="dialog" aria-modal="true" aria-label="账户登录">
      <form className="auth-card" onSubmit={onSubmit}>
        <button className="auth-close" type="button" onClick={onClose} aria-label="关闭登录面板">
          <X size={15} />
        </button>
        <span className="section-kicker">ACCOUNT</span>
        <h2>{isRegister ? "创建竞品分析账号" : "登录工作台"}</h2>
        <p>
          登录后会把后续上传、检索和分析结果绑定到你的账号；当前先用 JWT Bearer Token 完成 MVP 鉴权链路。
        </p>
        {isRegister && (
          <label>
            显示名称
            <input
              value={authForm.displayName}
              onChange={(event) => onFormChange("displayName", event.target.value)}
              placeholder="例如：Zao"
            />
          </label>
        )}
        <label>
          邮箱
          <input
            autoComplete="email"
            type="email"
            value={authForm.email}
            onChange={(event) => onFormChange("email", event.target.value)}
            placeholder="you@example.com"
          />
        </label>
        <label>
          密码
          <input
            autoComplete={isRegister ? "new-password" : "current-password"}
            type="password"
            value={authForm.password}
            onChange={(event) => onFormChange("password", event.target.value)}
            placeholder="至少 8 位"
          />
        </label>
        {authError && <div className="auth-error">{authError}</div>}
        <button className="button primary full" disabled={isAuthenticating} type="submit">
          <UserRound size={16} />
          {isAuthenticating ? "处理中..." : isRegister ? "注册并登录" : "登录"}
        </button>
        <button
          className="text-action"
          type="button"
          onClick={() => onModeChange(isRegister ? "login" : "register")}
        >
          {isRegister ? "已有账号？去登录" : "没有账号？创建一个"}
          <ChevronRight size={14} />
        </button>
      </form>
    </div>
  );
}

function App() {
  const fileInputRef = useRef(null);
  const pollingJobsRef = useRef(new Set());
  const retryingJobsRef = useRef(new Set());
  const [activeNav, setActiveNav] = useState("项目总览");
  const [searchQuery, setSearchQuery] = useState("");
  const [showFilter, setShowFilter] = useState(false);
  const [onlySmartDrive, setOnlySmartDrive] = useState(false);
  const [toast, setToast] = useState("");
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [ingestionJobs, setIngestionJobs] = useState([]);
  const [retryingJobIds, setRetryingJobIds] = useState(() => new Set());
  const [project, setProject] = useState(null);
  const [competitors, setCompetitors] = useState(initialCompetitors);
  const [workflowNodes, setWorkflowNodes] = useState([]);
  const [dataSources, setDataSources] = useState(fallbackDataSources);
  const [apiStatus, setApiStatus] = useState("connecting");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [authSession, setAuthSession] = useState(() => readAuthSession());
  const [showAuthPanel, setShowAuthPanel] = useState(false);
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({
    displayName: "Zao",
    email: "demo@competeiq.local",
    password: "password123",
  });
  const [authError, setAuthError] = useState("");
  const [isAuthenticating, setIsAuthenticating] = useState(false);
  const currentMeta = pageMeta[activeNav];
  const currentUser = authSession?.user;

  useEffect(() => {
    let ignore = false;

    async function loadApiData() {
      try {
        const [projectData, competitorData, workflowData, sourceData] = await Promise.all([
          fetchCurrentProject(),
          fetchCompetitors(),
          fetchWorkflowNodes(),
          fetchDataSources(),
        ]);
        if (ignore) return;
        setProject(projectData);
        setCompetitors(competitorData);
        setWorkflowNodes(workflowData);
        setDataSources(sourceData);
        setApiStatus("connected");
      } catch {
        if (ignore) return;
        setApiStatus("fallback");
        notify("后端暂不可用，已切换为本地演示数据");
      }
    }

    loadApiData();

    return () => {
      ignore = true;
    };
  }, []);

  useEffect(() => {
    let ignore = false;

    async function refreshCurrentUser() {
      if (!authSession?.access_token) return;
      try {
        const user = await fetchMe();
        if (ignore) return;
        const refreshedSession = { ...authSession, user };
        setAuthSession(refreshedSession);
        saveAuthSession(refreshedSession);
      } catch {
        if (ignore) return;
        clearAuthSession();
        setAuthSession(null);
        notify("登录已失效，请重新登录");
      }
    }

    refreshCurrentUser();

    return () => {
      ignore = true;
    };
  }, [authSession?.access_token]);

  useEffect(() => {
    let ignore = false;

    async function loadIngestionJobs() {
      if (!authSession?.access_token) {
        setIngestionJobs([]);
        return;
      }
      try {
        const jobs = await fetchIngestionJobs(10);
        if (ignore) return;
        setIngestionJobs(jobs);
        jobs
          .filter((job) => !["completed", "failed"].includes(job.status))
          .forEach((job) => pollIngestionJob(job.id));
      } catch {
        if (!ignore) setIngestionJobs([]);
      }
    }

    loadIngestionJobs();

    return () => {
      ignore = true;
    };
  }, [authSession?.access_token]);

  const filteredCompetitors = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return competitors.filter((item) => {
      const matchesQuery =
        !query ||
        [item.brand, item.name, item.advantage, item.audience].some((value) =>
          value.toLowerCase().includes(query),
        );
      const matchesDrive = !onlySmartDrive || item.drive.includes("NOA") || item.drive.includes("FSD");
      return matchesQuery && matchesDrive;
    });
  }, [searchQuery, onlySmartDrive]);

  const sourceOverviewCards = useMemo(
    () =>
      dataSources.map((source) => ({
        type: source.name,
        count: sourceStatusText[source.integration_status] ?? source.integration_status,
        progress: source.reliability,
        tone: sourceToneByCategory[source.category] ?? "web",
      })),
    [dataSources],
  );

  const notify = (message) => {
    setToast(message);
    window.setTimeout(() => setToast(""), 2400);
  };

  const handleFiles = async (files) => {
    const nextFiles = Array.from(files || []);
    if (!nextFiles.length) return;
    if (!currentUser) {
      setShowAuthPanel(true);
      notify("请先登录，再上传资料到你的项目知识库");
      return;
    }
    try {
      const result = await uploadFilesAsync(nextFiles);
      setUploadedFiles((current) => [
        ...current,
        ...result.files.map((file) => file.filename),
      ]);
      if (result.job_id) {
        setIngestionJobs((current) => [
          {
            id: result.job_id,
            status: "queued",
            total_files: result.files.length,
            processed_files: 0,
            filenames: result.files.map((file) => file.filename),
          },
          ...current,
        ]);
        pollIngestionJob(result.job_id);
      }
      notify(`已入队 ${result.files.length} 个文件，Worker 将异步解析`);
    } catch {
      setUploadedFiles((current) => [...current, ...nextFiles.map((file) => file.name)]);
      notify("异步上传接口暂不可用，请确认 FastAPI 与 Redis 已启动");
    }
  };

  const pollIngestionJob = (jobId, attempt = 0) => {
    if (attempt === 0 && pollingJobsRef.current.has(jobId)) return;
    pollingJobsRef.current.add(jobId);
    window.setTimeout(async () => {
      try {
        const job = await fetchIngestionJob(jobId);
        setIngestionJobs((current) =>
          current.map((item) => (item.id === jobId ? { ...item, ...job } : item)),
        );
        if (!["completed", "failed"].includes(job.status) && attempt < 60) {
          pollIngestionJob(jobId, attempt + 1);
        }
        if (job.status === "completed") {
          pollingJobsRef.current.delete(jobId);
          notify(`资料解析完成：${job.processed_files}/${job.total_files} 个文件`);
        }
        if (job.status === "failed") {
          pollingJobsRef.current.delete(jobId);
          notify(`资料解析失败：${job.error_message ?? "请查看 worker 日志"}`);
        }
      } catch {
        if (attempt < 8) pollIngestionJob(jobId, attempt + 1);
        else pollingJobsRef.current.delete(jobId);
      }
    }, attempt < 3 ? 1200 : 2500);
  };

  const handleRetryJob = async (jobId) => {
    if (retryingJobsRef.current.has(jobId)) return;
    retryingJobsRef.current.add(jobId);
    setRetryingJobIds((current) => new Set(current).add(jobId));
    try {
      const job = await retryFailedIngestionJob(jobId);
      setIngestionJobs((current) =>
        current.map((item) => (item.id === jobId ? { ...item, ...job } : item)),
      );
      pollIngestionJob(jobId);
      notify("失败文件已重新入队，Worker 会继续处理");
    } catch {
      notify("重试失败，请确认该任务仍有失败文件且 Redis 正在运行");
    } finally {
      setRetryingJobIds((current) => {
        const next = new Set(current);
        next.delete(jobId);
        return next;
      });
      retryingJobsRef.current.delete(jobId);
    }
  };

  const handleNewAnalysis = async () => {
    setIsAnalyzing(true);
    try {
      const response = await runAnalysis("分析新能源中型 SUV 竞品");
      notify(`分析任务已返回：${response.status} · ${response.run_id.slice(0, 8)}`);
    } catch {
      notify("分析接口暂不可用，请确认 FastAPI 服务是否运行在 8000 端口");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleAuthFormChange = (field, value) => {
    setAuthForm((current) => ({ ...current, [field]: value }));
    setAuthError("");
  };

  const handleAuthSubmit = async (event) => {
    event.preventDefault();
    setIsAuthenticating(true);
    setAuthError("");
    try {
      const payload = {
        email: authForm.email.trim(),
        password: authForm.password,
      };
      const session =
        authMode === "register"
          ? await registerUser({ ...payload, display_name: authForm.displayName.trim() || undefined })
          : await loginUser(payload);
      saveAuthSession(session);
      setAuthSession(session);
      try {
        setProject(await fetchCurrentProject());
      } catch {
        // 登录成功不应被项目摘要刷新失败阻断。
      }
      setShowAuthPanel(false);
      notify(`已登录：${session.user.display_name ?? session.user.email}`);
    } catch (error) {
      setAuthError(error.message || "认证失败，请检查邮箱和密码");
    } finally {
      setIsAuthenticating(false);
    }
  };

  const handleLogout = () => {
    clearAuthSession();
    setAuthSession(null);
    pollingJobsRef.current.clear();
    setIngestionJobs([]);
    notify("已退出登录，本地 token 已清除");
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><span /><span /></div>
          <div>
            <strong>CompeteIQ</strong>
            <small>AI Intelligence Workspace</small>
          </div>
        </div>

        <nav className="primary-nav" aria-label="主要导航">
          {navItems.map(({ label, icon: Icon }) => (
            <button
              className={activeNav === label ? "nav-item active" : "nav-item"}
              key={label}
              onClick={() => {
                setActiveNav(label);
              }}
            >
              <Icon size={17} strokeWidth={1.7} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button className="project-switcher" onClick={() => notify("项目切换器已打开")}>
            <span><small>当前项目</small><strong>{project?.name ?? "新能源中型 SUV 竞品分析"}</strong></span>
            <ChevronDown size={15} />
          </button>
          <button className="profile" onClick={currentUser ? handleLogout : () => setShowAuthPanel(true)}>
            <span className="avatar">{(currentUser?.display_name ?? currentUser?.email ?? "G").slice(0, 1).toUpperCase()}</span>
            <span><strong>{currentUser?.display_name ?? "访客模式"}</strong><small>{currentUser?.email ?? "点击登录账号"}</small></span>
            <ChevronDown size={15} />
          </button>
          <button className="collapse" aria-label="收起侧边栏"><PanelLeftClose size={16} /></button>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="title-group">
            <div className="eyebrow">{currentMeta[0]}</div>
            <h1>{currentMeta[1]} <Star size={18} color="#cf8b19" /></h1>
            <p>{currentMeta[2]}</p>
          </div>
          <div className="top-actions">
            <span className={`api-badge ${apiStatus}`}>{apiStatus === "connected" ? "API 已连接" : apiStatus === "fallback" ? "本地演示数据" : "连接 API..."}</span>
            <button className="account-chip" onClick={currentUser ? handleLogout : () => setShowAuthPanel(true)}>
              <UserRound size={15} />
              {currentUser ? `${currentUser.display_name ?? currentUser.email} · 退出` : "登录 / 注册"}
            </button>
            <span className="updated">最后更新：{project?.updated_at?.slice(0, 10) ?? "今天"} 10:30</span>
            <button className="button secondary" onClick={() => notify("分享链接已复制")}><Share2 size={16} />分享</button>
            <button className="button secondary" onClick={() => notify("正在生成 Markdown / PDF 报告")}><FileText size={16} />导出报告</button>
            <button className="button primary" disabled={isAnalyzing} onClick={handleNewAnalysis}><CirclePlus size={17} />{isAnalyzing ? "分析中" : "新建分析"}</button>
          </div>
        </header>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.doc,.docx,.xls,.xlsx,.txt"
          hidden
          onChange={(event) => handleFiles(event.target.files)}
        />

        {activeNav !== "项目总览" ? (
          <WorkspacePage activeNav={activeNav} notify={notify} onUpload={() => fileInputRef.current?.click()} onRetryJob={handleRetryJob} retryingJobIds={retryingJobIds} competitors={competitors} workflowNodes={workflowNodes} dataSources={dataSources} ingestionJobs={ingestionJobs} />
        ) : (
        <div className="dashboard-grid">
          <section className="main-column">
            <section className="surface source-section">
              <div className="section-heading">
                <div>
                  <span className="section-kicker">KNOWLEDGE INGESTION</span>
                  <h2>知识库摄取进度</h2>
                </div>
                <div className="ingestion-summary"><span className="live-dot" />已解析 78 份资料 · 86% 完成</div>
              </div>
              <div className="source-grid">
                {sourceOverviewCards.map((source) => (
                  <button className="source-card" key={source.type} onClick={() => notify(`${source.type}处理队列已打开`)}>
                    <span className={`file-icon ${source.tone}`}>{source.type.slice(0, 1)}</span>
                    <span className="source-meta"><strong>{source.type}</strong><small>{source.count}</small></span>
                    <span className="progress-track"><span style={{ width: `${source.progress}%` }} /></span>
                    <b>{source.progress}%</b>
                  </button>
                ))}
                <button className="upload-card" onClick={() => fileInputRef.current?.click()}>
                  <UploadCloud size={22} />
                  <span><strong>拖拽或点击上传</strong><small>支持 PDF / Word / Excel</small></span>
                </button>
              </div>
              {!!uploadedFiles.length && <div className="upload-queue"><Check size={14} /> 最近上传：{uploadedFiles.slice(-3).join("、")}</div>}
              {!!ingestionJobs.length && (
                <div className="job-strip">
                  {ingestionJobs.slice(0, 2).map((job) => (
                    <div className={`job-pill ${job.status}`} key={job.id}>
                      <span>{job.status}</span>
                      <strong>{job.processed_files ?? 0}/{job.total_files}</strong>
                      <small>{(job.filenames ?? []).slice(0, 2).join("、") || job.id.slice(0, 8)}</small>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="surface matrix-section">
              <div className="section-heading matrix-heading">
                <div>
                  <span className="section-kicker">COMPETITOR MATRIX</span>
                  <h2>竞品对比矩阵 <span className="count-pill">{filteredCompetitors.length} 款车型</span></h2>
                </div>
                <div className="matrix-tools">
                  <label className="search-field"><Search size={14} /><input value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="搜索车型、优势或人群" /></label>
                  <button className={showFilter ? "icon-button active" : "icon-button"} onClick={() => setShowFilter(!showFilter)}><Filter size={15} />筛选</button>
                  <button className="icon-button" onClick={() => notify("竞品矩阵 CSV 已导出")}><Download size={15} />导出</button>
                  <button className="dots" aria-label="更多"><MoreHorizontal size={17} /></button>
                </div>
              </div>
              {showFilter && (
                <div className="filter-strip">
                  <button className={onlySmartDrive ? "filter-chip active" : "filter-chip"} onClick={() => setOnlySmartDrive(!onlySmartDrive)}>
                    <BrainCircuit size={14} />仅看高阶智驾
                  </button>
                  <button className="filter-chip" onClick={() => setSearchQuery("家庭")}><UserRound size={14} />家庭用户</button>
                  <button className="filter-chip" onClick={() => { setOnlySmartDrive(false); setSearchQuery(""); }}><X size={14} />清除筛选</button>
                </div>
              )}
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>品牌 / 车型</th><th>价格区间（万元）</th><th>动力与续航（CLTC）</th><th>智能驾驶</th><th>智能座舱</th><th>核心优势</th><th>主要短板</th><th>目标人群</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredCompetitors.map((item) => (
                      <tr key={item.name}>
                        <td><div className="car-name"><span className={`car-badge ${item.badgeTone}`}>{item.badge}</span><span><strong>{item.name}</strong><small>{item.brand}</small></span></div></td>
                        <td className="numeric">{item.price}</td>
                        <td><strong>{item.power}</strong><small>{item.range}</small></td>
                        <td><strong>{item.drive}</strong></td>
                        <td>{item.cockpit}</td>
                        <td>{item.advantage}</td>
                        <td>{item.weakness}</td>
                        <td>{item.audience}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!filteredCompetitors.length && <div className="empty-state">没有匹配的竞品，尝试清除筛选条件。</div>}
              </div>
            </section>

            <section className="insight-panels">
              <article className="surface chart-panel">
                <div className="chart-title"><span><BarChart3 size={15} />能力雷达图</span><small>综合评分</small></div>
                <EChart option={radarOption} />
              </article>
              <article className="surface chart-panel">
                <div className="chart-title"><span><Boxes size={15} />核心能力覆盖度</span><small>Top 2 对比</small></div>
                <EChart option={barOption} />
              </article>
              <article className="surface chart-panel narrow">
                <div className="chart-title"><span><Gauge size={15} />价格分布</span><small>万元</small></div>
                <EChart option={donutOption} />
              </article>
              <article className="surface swot-panel">
                <div className="chart-title"><span><SlidersHorizontal size={15} />SWOT 分析</span><small>行业整体</small></div>
                <div className="swot-grid">
                  <div><b>S</b><strong>优势</strong><p>三电技术成熟<br />智能化渗透快</p></div>
                  <div><b>W</b><strong>劣势</strong><p>品牌同质化严重<br />盈利能力承压</p></div>
                  <div><b>O</b><strong>机会</strong><p>智驾体验差异化<br />海外市场扩张</p></div>
                  <div><b>T</b><strong>威胁</strong><p>价格战持续<br />政策与补贴退坡</p></div>
                </div>
              </article>
            </section>
          </section>

          <aside className="right-rail">
            <section className="surface opportunity-panel">
              <div className="section-heading compact"><div><span className="section-kicker">AI INSIGHTS</span><h2>关键机会洞察</h2></div><Sparkles size={18} color="#bd7a18" /></div>
              <div className="opportunity-list">
                {insights.map((insight, index) => (
                  <button key={insight.title} onClick={() => notify(`洞察 ${index + 1} 已加入报告`)}>
                    <span className="opportunity-icon">{index === 0 ? <BrainCircuit size={15} /> : index === 1 ? <Gauge size={15} /> : <Link2 size={15} />}</span>
                    <span><strong>{insight.title}</strong><small>{insight.detail}</small></span>
                    <em className={index === 0 ? "high" : ""}>{insight.level}</em>
                  </button>
                ))}
              </div>
                  <button className="text-action" onClick={() => setActiveNav("洞察看板")}>查看全部洞察 <ChevronRight size={14} /></button>
            </section>

            <section className="surface graph-panel">
              <div className="section-heading compact"><div><span className="section-kicker">LANGGRAPH RUN</span><h2>分析运行状态</h2></div><button className="mini-action" onClick={() => notify("已打开 LangSmith trace")}>查看详情</button></div>
              <div className="graph-flow">
                <span className="graph-node">__start__</span><i /><span className="graph-node complete">需求理解 <Check size={11} /></span>
                <i className="vertical" /><span className="graph-node complete">资料检索 <Check size={11} /></span>
                <i className="vertical" /><span className="graph-node active">竞品分析 <Bot size={11} /></span>
                <i className="vertical" /><span className="graph-node">报告输出</span>
              </div>
              <dl className="run-stats">
                <div><dt>运行状态</dt><dd className="success"><span className="live-dot" />分析中</dd></div>
                <div><dt>开始时间</dt><dd>10:22:18</dd></div>
                <div><dt>已运行</dt><dd>6m 23s</dd></div>
                <div><dt>调用模型</dt><dd>Claude Sonnet</dd></div>
                <div><dt>已处理 Tokens</dt><dd>128,642</dd></div>
              </dl>
            </section>

            <section className="rail-note">
              <Network size={17} />
              <div><strong>为什么使用 LangGraph？</strong><p>把检索、抽取、对比与生成拆成可观测节点，支持重试、调试和人工审核。</p></div>
            </section>
          </aside>
        </div>
        )}
      </main>
      {showAuthPanel && (
        <AuthPanel
          authError={authError}
          authForm={authForm}
          authMode={authMode}
          isAuthenticating={isAuthenticating}
          onClose={() => setShowAuthPanel(false)}
          onFormChange={handleAuthFormChange}
          onModeChange={(mode) => {
            setAuthMode(mode);
            setAuthError("");
          }}
          onSubmit={handleAuthSubmit}
        />
      )}
      {toast && <div className="toast"><Check size={15} />{toast}</div>}
    </div>
  );
}

export default App;
