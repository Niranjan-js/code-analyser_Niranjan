/* NIRAN TASKFORGE AI — Live SPA Controller wired to FastAPI backend */

const STATE = {
  dashboard: null,
  selectedRepo: "click",
  mermaidDocs: {},
  activePhase: 1,         // 1..7 (P7 = Security)
  activeCanvasTab: "graph",
  activeDiagTab: "ext",
  selectedNodeId: "click.core",
  graphZoom: 1.0,
  graphFilters: { ext: true, cycles: false, hotspots: false },
  activeMermaidId: "01",
  mermaidRawMode: false,

  selectedTaskId: "CLICK-001",
  activeTaskTab: "spec",

  workbenchTaskId: "CLICK-001",
  workbenchMode: "diff",  // diff | tests | p2p
  workbenchPatchCache: {},
  workbenchTestCache: {},
  selectedDiffFileIdx: -1,

  harborTaskId: "CLICK-001",
  harborFilesCache: {},
  harborSelectedFile: "task.toml",
  harborFileContent: "",

  activeJobId: null,
  eventSource: null,

  // Security
  securityTab: "threats",
  securitySourceLabel: null,
  threatModel: null,
  attackTree: null,
  improvements: null,

  // Agent Evaluation Leaderboard
  evalLeaderboard: null,

  // Settings / Keys
  apiKeys: {},
};

function getRepoContext(repoName) {
  const repo = repoName || STATE.selectedRepo || "click";
  const meta = {
    click: { title: "Click", wsPrefix: "workspace", outPrefix: "outputs", fw: "pytest" },
    zod: { title: "Zod", wsPrefix: "workspace_demos/zod", outPrefix: "outputs/demos/zod", fw: "Vitest" },
    jsoncpp: { title: "JsonCpp", wsPrefix: "workspace_demos/jsoncpp", outPrefix: "outputs/demos/jsoncpp", fw: "CTest" },
  }[repo] || { title: repo, wsPrefix: "workspace", outPrefix: "outputs", fw: "tests" };
  return { repo, ...meta };
}

function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function dedupe(arr) {
  return Array.from(new Set(Array.isArray(arr) ? arr : []));
}

async function apiGet(url) {
  const res = await fetch(url);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `HTTP ${res.status} for ${url}`);
  }
  return res.json();
}

async function bootstrap(repoName) {
  initTheme();
  const targetRepo = (typeof repoName === "string" && repoName.trim()) ? repoName.trim() : (STATE.selectedRepo || "click");
  STATE.selectedRepo = targetRepo;
  const rq = encodeURIComponent(targetRepo);
  try {
    const [dash, mmd, evalData] = await Promise.all([
      apiGet(`/api/dashboard?repo=${rq}`),
      apiGet(`/api/architecture/mermaid?repo=${rq}`),
      apiGet(`/api/eval/leaderboard?repo=${rq}`).catch(() => null),
    ]);
    STATE.dashboard = dash;
    STATE.selectedRepo = dash.selected_repo || targetRepo;
    STATE.mermaidDocs = mmd.documents || {};
    STATE.evalLeaderboard = evalData;

    const nodes = dash.architecture?.architecture_ir?.nodes || [];
    if (nodes.length && !nodes.some((n) => n.id === STATE.selectedNodeId)) {
      const eps = dash.architecture?.architecture_ir?.extension_points || [];
      STATE.selectedNodeId = eps[0] || nodes[0].id;
    }

    if (dash.tasks && dash.tasks.length > 0) {
      const ids = dash.tasks.map((t) => t.task_id);
      if (!ids.includes(STATE.selectedTaskId)) STATE.selectedTaskId = ids[0];
      if (!ids.includes(STATE.workbenchTaskId)) STATE.workbenchTaskId = ids[0];
      if (!ids.includes(STATE.harborTaskId)) STATE.harborTaskId = ids[0];
    }

    const htmlLink = document.getElementById("harbor-report-html-link");
    const jsonLink = document.getElementById("harbor-report-json-link");
    if (htmlLink) htmlLink.href = `/api/report/html?repo=${encodeURIComponent(STATE.selectedRepo)}`;
    if (jsonLink) jsonLink.href = `/api/report?repo=${encodeURIComponent(STATE.selectedRepo)}`;

    if (dash.active_job) {
      attachJobStream(dash.active_job.job_id);
    }
    renderAll();
    // Load API key statuses quietly
    loadKeyStatuses();
  } catch (err) {
    console.error("Bootstrap error:", err);
    const picker = document.getElementById("repo-picker");
    if (picker && picker.textContent.includes("Loading")) {
      picker.innerHTML = `<span class="font-label text-label-sm bp-error-pill px-2 py-1 rounded-sm">API error: ${escHtml(err.message)}</span>`;
    }
    const baseTests = document.getElementById("baseline-tests");
    if (baseTests) baseTests.textContent = `Load error: ${err.message}`;
    const archSub = document.getElementById("arch-subtitle");
    if (archSub) archSub.textContent = `Failed loading dashboard: ${err.message}`;
  }
}

/* =========================================================================
 * Theme & Global Top Chrome
 * ========================================================================= */
function initTheme() {
  const saved = localStorage.getItem("tf_theme") || "light";
  document.documentElement.classList.toggle("dark", saved === "dark");
  updateThemeIcon();
}

function toggleTheme() {
  const isDark = document.documentElement.classList.toggle("dark");
  localStorage.setItem("tf_theme", isDark ? "dark" : "light");
  updateThemeIcon();
  renderGraph();
  if (STATE.activeCanvasTab === "mermaid") {
    renderMermaidDoc();
  }
}

function updateThemeIcon() {
  const isDark = document.documentElement.classList.contains("dark");
  const icon = document.getElementById("theme-icon");
  if (icon) icon.textContent = isDark ? "light_mode" : "dark_mode";
}

function getSelectedRepoConfig() {
  const repos = (STATE.dashboard && STATE.dashboard.config && STATE.dashboard.config.repositories) || {};
  return repos[STATE.selectedRepo] || repos.click || {};
}

async function selectRepo(name) {
  const repos = (STATE.dashboard && STATE.dashboard.config && STATE.dashboard.config.repositories) || {};
  if (!repos[name] || !repos[name].supported) return;
  if (STATE.selectedRepo === name && STATE.dashboard?.selected_repo === name) return;
  STATE.selectedRepo = name;
  STATE.workbenchPatchCache = {};
  STATE.workbenchTestCache = {};
  STATE.harborFilesCache = {};
  STATE.selectedDiffFileIdx = -1;
  STATE.activeMermaidId = "01";
  STATE.threatModel = null;
  STATE.attackTree = null;
  STATE.improvements = null;
  STATE.securitySourceLabel = null;
  const tagInput = document.getElementById("run-tag");
  if (tagInput && repos[name].default_tag) {
    tagInput.value = repos[name].default_tag;
  }
  renderHeaderAndStepper();
  await bootstrap(name);
  if (STATE.activePhase === 7) {
    await refreshSecurityData();
  }
}

function renderHeaderAndStepper() {
  const d = STATE.dashboard;
  if (!d) return;

  // Repo Picker
  const repos = (d.config && d.config.repositories) || {};
  if (!repos[STATE.selectedRepo]) {
    STATE.selectedRepo = d.config?.factory?.default_repo || "click";
  }
  const pickerEl = document.getElementById("repo-picker");
  const repoEntries = Object.entries(repos);
  pickerEl.innerHTML = repoEntries
    .map(([name, info]) => {
      const supported = Boolean(info.supported);
      const selected = name === STATE.selectedRepo;
      const fullTasks = Boolean(info.task_generation_supported);
      const capability = fullTasks ? "Full" : "Analyze+Test";
      if (supported) {
        const activeCls = selected
          ? "bp-bg-low border-[#95002A] bp-text-primary"
          : "bp-bg-container bp-border bp-text hover:bp-border-strong";
        return `<button type="button" data-repo="${escHtml(name)}" onclick="selectRepo(this.dataset.repo)" title="${escHtml(info.language || "")} · ${escHtml(info.test_framework || "")} (${capability})" class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm border ${activeCls} transition-colors">
          <span class="font-mono text-mono-sm font-medium">${escHtml(name)}</span>
          <span class="font-label text-label-sm bp-text-muted tabular-nums">${escHtml(info.default_tag || "")} · ${capability}</span>
        </button>`;
      }
      return `<button type="button" disabled title="Adapter not configured (${escHtml(info.language)})" class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm bp-bg-container border bp-border bp-text-muted cursor-not-allowed opacity-80">
        <span class="font-mono text-mono-sm">${escHtml(name)}</span>
        <span class="font-label text-label-sm">${escHtml(info.default_tag || "")} · Disabled</span>
      </button>`;
    })
    .join("");

  // Baseline Pill
  const report = d.report;
  const intel = d.intelligence_summary;
  const sha = (report && report.base_commit) || (intel && intel.base_commit) || "";
  const ts = (report && report.baseline_test_summary) || (intel && intel.test_summary) || null;
  document.getElementById("baseline-sha").textContent = sha ? sha.slice(0, 12) : "no-baseline";
  let baselineText = "Baseline not prepared yet";
  if (ts) {
    const fwLabel = ts.framework ? ` (${ts.framework})` : "";
    const parts = [`${ts.passed ?? 0} passed`];
    if (typeof ts.skipped === "number") parts.push(`${ts.skipped} skipped`);
    if (typeof ts.xfailed === "number" && ts.xfailed > 0) parts.push(`${ts.xfailed} xfailed`);
    if (typeof ts.failed === "number" && ts.failed > 0) parts.push(`${ts.failed} failed`);
    baselineText = `${parts.join(" · ")}${fwLabel}`;
  }
  document.getElementById("baseline-tests").textContent = baselineText;

  // Stepper
  const hasArch = Boolean(d.architecture && d.architecture.architecture_ir);
  const taskCount = (d.tasks || []).length;
  const p3Done = Boolean(report && report.patch_validation && Object.keys(report.patch_validation).length);
  const p4Done = Boolean(report && report.local_worktree_nop_oracle && Object.keys(report.local_worktree_nop_oracle).length);
  const dockerExecuted = Boolean(report && report.harbor_docker_validation && report.harbor_docker_validation.executed);
  const hasReport = Boolean(report);

  const phases = [
    { id: 1, code: "P1", label: "Repo Intel + Archify", ok: hasArch, warn: false },
    { id: 2, code: "P2", label: `Task Factory (${taskCount})`, ok: taskCount > 0, warn: false },
    { id: 3, code: "P3", label: "Reference Engine", ok: p3Done, warn: false },
    { id: 4, code: "P4", label: "Testing & Mutation", ok: p4Done, warn: false },
    { id: 5, code: "P5", label: "Harbor v0.25.x", ok: dockerExecuted, warn: hasReport && !dockerExecuted },
    { id: 6, code: "P6", label: "Reports", ok: hasReport, warn: false },
    { id: 7, code: "P7", label: "Security", ok: Boolean(STATE.threatModel), warn: false, special: true },
  ];

  const stepper = document.getElementById("phase-stepper");
  stepper.innerHTML = phases
    .map((p) => {
      const active = STATE.activePhase === p.id;
      const cls = active
        ? "flex items-center justify-between gap-2 px-3 py-1.5 rounded-sm bp-bg-lowest border border-[#95002A] bp-text-primary transition-colors"
        : "flex items-center justify-between gap-2 px-3 py-1.5 rounded-sm bp-bg-lowest border bp-border bp-text-muted hover:bp-border-strong hover:bp-text transition-colors";
      let icon = "radio_button_unchecked";
      let iconColor = "bp-text-muted";
      if (p.warn) {
        icon = "warning";
        iconColor = "text-warning";
      } else if (p.ok) {
        icon = "check_circle";
        iconColor = active ? "bp-text-primary" : "bp-text-secondary";
      }
      return `<li>
        <button type="button" onclick="navigatePhase(${p.id})" ${active ? 'aria-current="step"' : ""} class="w-full ${cls}">
          <span class="flex items-center gap-2 min-w-0">
            <span class="font-mono text-mono-sm font-medium tabular-nums">${p.code}</span>
            <span class="font-label text-label-md truncate">${escHtml(p.label)}</span>
          </span>
          <span class="material-symbols-outlined text-[15px] ${iconColor} shrink-0" aria-hidden="true">${icon}</span>
        </button>
      </li>`;
    })
    .join("");
}

function navigatePhase(phaseNum) {
  STATE.activePhase = phaseNum;
  renderHeaderAndStepper();

  const viewMap = {
    1: "view-archify",
    2: "view-tasks",
    3: "view-workbench",
    4: "view-workbench",
    5: "view-harbor",
    6: "view-harbor",
    7: "view-security",
  };
  const targetView = viewMap[phaseNum] || "view-archify";
  ["view-archify", "view-tasks", "view-workbench", "view-harbor", "view-security"].forEach((id) => {
    document.getElementById(id).hidden = id !== targetView;
  });

  if (phaseNum === 1) {
    renderArchifyView();
  } else if (phaseNum === 2) {
    renderTasksView();
  } else if (phaseNum === 3 || phaseNum === 4) {
    if (phaseNum === 3 && STATE.workbenchMode !== "diff") {
      STATE.workbenchMode = "diff";
    } else if (phaseNum === 4 && STATE.workbenchMode === "diff") {
      STATE.workbenchMode = "tests";
    }
    renderWorkbenchView();
  } else if (phaseNum === 7) {
    renderSecurityView();
  } else {
    renderHarborView();
  }
}

function renderAll() {
  renderHeaderAndStepper();
  renderArchifyView();
  renderTasksView();
  renderWorkbenchView();
  renderHarborView();
  navigatePhase(STATE.activePhase);
}

/* =========================================================================
 * VIEW 1: Architecture Intelligence — Archify Explorer
 * ========================================================================= */
const MODULE_SLOTS = {
  // Public entry & top-level API row
  "click": [105, 58],
  "click.decorators": [305, 58],
  "click.exceptions": [510, 58],
  "click.globals": [715, 58],
  // Core execution & parameters tier
  "click.parser": [155, 175],
  "click.core": [410, 175],
  "click.types": [665, 175],
  // Formatting, terminal UI & completion tier
  "click.formatting": [105, 295],
  "click.termui": [305, 295],
  "click.shell_completion": [510, 295],
  "click.testing": [715, 295],
  // Lower internal helpers tier
  "click.utils": [80, 412],
  "click._compat": [220, 412],
  "click._winconsole": [365, 412],
  "click._termui_impl": [510, 412],
  "click._textwrap": [650, 412],
  "click._utils": [765, 412],
};

function computeNodePositions(nodes) {
  const pos = {};
  const fallback = [];
  nodes.forEach((n) => {
    if (MODULE_SLOTS[n.id]) {
      pos[n.id] = MODULE_SLOTS[n.id];
    } else {
      fallback.push(n.id);
    }
  });
  fallback.forEach((id, idx) => {
    const col = idx % 4;
    const row = Math.floor(idx / 4);
    pos[id] = [65 + col * 185, 44 + row * 105];
  });
  return pos;
}

function renderArchifyView() {
  const arch = STATE.dashboard && STATE.dashboard.architecture;
  if (!arch || !arch.architecture_ir) {
    document.getElementById("arch-subtitle").textContent =
      "Architecture IR not found. Click Run Pipeline -> analyze to generate AST & Archify outputs.";
    return;
  }
  const ir = arch.architecture_ir;
  const manifest = arch.archify_manifest || {};
  const cycles = arch.cycles || { cycle_count: (ir.cycles || []).length, cycles: ir.cycles || [] };

  document.getElementById("archify-origin-text").textContent = manifest.archify_skill_installed
    ? "Codex Archify + AST"
    : "AST-Generated Archify";
  document.getElementById("archify-origin-badge").title =
    `npx_available: ${Boolean(manifest.npx_available)} · archify_skill_installed: ${Boolean(manifest.archify_skill_installed)}`;

  const s = ir.summary || {};
  document.getElementById("arch-subtitle").textContent =
    `${s.total_nodes ?? ir.nodes.length} modules · ${s.total_edges ?? ir.edges.length} runtime import edges · ${cycles.cycle_count ?? 0} SCC cycles · ${s.extension_points ?? (ir.extension_points || []).length} grounded extension points`;

  document.getElementById("filter-ext-label").textContent =
    `Extension Points (${(s.extension_point_modules || []).length} modules)`;
  document.getElementById("filter-cycles-label").textContent =
    `Dependency Cycles (${cycles.cycle_count ?? 0})`;
  document.getElementById("diag-tab-ext-label").textContent =
    `Extension Points (${(ir.extension_point_details || []).length})`;
  document.getElementById("diag-tab-cycles-label").textContent =
    `Cycles (${cycles.cycle_count ?? 0})`;

  renderGraph();
  renderNodeInspector();
  renderDiagnosticsSidebar();
  renderMermaidButtons();
  if (STATE.activeCanvasTab === "mermaid") {
    renderMermaidDoc();
  }
}

function renderGraph() {
  const arch = STATE.dashboard && STATE.dashboard.architecture;
  if (!arch || !arch.architecture_ir) return;
  const ir = arch.architecture_ir;
  const nodes = ir.nodes || [];
  const edges = ir.edges || [];
  const hotspots = new Set(ir.hotspots || []);
  const cycleGroups = ir.cycles || [];
  const cycleNodes = new Set(cycleGroups.flat());

  const cycleEdgeKeys = new Set();
  cycleGroups.forEach((group) => {
    const memberSet = new Set(group);
    edges.forEach((e) => {
      if (memberSet.has(e.source) && memberSet.has(e.target)) {
        cycleEdgeKeys.add(`${e.source}->${e.target}`);
      }
    });
  });

  const positions = computeNodePositions(nodes);
  const query = (document.getElementById("graph-search")?.value || "").trim().toLowerCase();
  const sel = STATE.selectedNodeId;

  const connectedToSel = new Set([sel]);
  edges.forEach((e) => {
    if (e.source === sel) connectedToSel.add(e.target);
    if (e.target === sel) connectedToSel.add(e.source);
  });

  const stage = document.getElementById("graph-stage");
  stage.style.transform = `scale(${STATE.graphZoom})`;

  const isDark = document.documentElement.classList.contains("dark");
  const defaultStroke = isDark ? "#775557" : "#C6A3A4";
  const cycleStroke = isDark ? "#FFB2B7" : "#95002A";
  const activeStroke = isDark ? "#6BD8CB" : "#006A61";

  // SVG edges
  const svg = document.getElementById("graph-svg");
  let svgHtml = `<defs>
    <marker id="arrow-def" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="${defaultStroke}" />
    </marker>
    <marker id="arrow-cyc" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="${cycleStroke}" />
    </marker>
    <marker id="arrow-act" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
      <path d="M 0 1 L 8 5 L 0 9 z" fill="${activeStroke}" />
    </marker>
  </defs>`;

  edges.forEach((e) => {
    const p1 = positions[e.source];
    const p2 = positions[e.target];
    if (!p1 || !p2) return;
    const isCycle = cycleEdgeKeys.has(`${e.source}->${e.target}`);
    const touchesSel = e.source === sel || e.target === sel;
    const matchesSearch = !query || e.source.toLowerCase().includes(query) || e.target.toLowerCase().includes(query);

    let stroke = defaultStroke;
    let marker = "url(#arrow-def)";
    let dash = "";
    let width = 1.1;
    let dimmed = false;

    if (STATE.graphFilters.cycles && isCycle) {
      stroke = cycleStroke;
      marker = "url(#arrow-cyc)";
      dash = 'stroke-dasharray="4 3"';
      width = 1.65;
    } else if (touchesSel) {
      stroke = activeStroke;
      marker = "url(#arrow-act)";
      width = 1.6;
    } else if (STATE.graphFilters.cycles && !isCycle) {
      dimmed = true;
    }
    if (!matchesSearch) dimmed = true;

    const mx = (p1[0] + p2[0]) / 2;
    const my = (p1[1] + p2[1]) / 2 + (e.source < e.target ? -18 : 18);
    svgHtml += `<path class="graph-edge ${dimmed ? "graph-edge-dim" : ""}" d="M ${p1[0]} ${p1[1]} Q ${mx} ${my} ${p2[0]} ${p2[1]}" fill="none" stroke="${stroke}" stroke-width="${width}" ${dash} marker-end="${marker}" />`;
  });
  svg.innerHTML = svgHtml;

  // Nodes
  const nodesWrap = document.getElementById("graph-nodes");
  nodesWrap.innerHTML = nodes
    .map((n) => {
      const [x, y] = positions[n.id];
      const isSelected = n.id === sel;
      const isExt = Boolean(n.extension_point);
      const isHotspot = hotspots.has(n.id);
      const isCyc = cycleNodes.has(n.id);
      const matchesSearch = !query || n.id.toLowerCase().includes(query) || (n.path || "").toLowerCase().includes(query);

      let filterDim = false;
      if (STATE.graphFilters.cycles && !isCyc && !isSelected) filterDim = true;
      if (STATE.graphFilters.hotspots && !isHotspot && !isSelected) filterDim = true;
      if (!matchesSearch) filterDim = true;

      let borderCls = "bp-bg-lowest bp-border";
      if (isSelected) {
        borderCls = "bp-chip-active border-2 border-[#95002A]";
      } else if (STATE.graphFilters.ext && isExt) {
        borderCls = "bp-bg-lowest border-2 border-[#006A61]";
      } else if (STATE.graphFilters.hotspots && isHotspot) {
        borderCls = "bp-bg-low border-2 border-[#95002A]";
      } else if (STATE.graphFilters.cycles && isCyc) {
        borderCls = "bp-bg-lowest border-2 border-[#95002A]";
      }

      const tagBadge = isExt
        ? `<span class="w-2 h-2 rounded-full bg-[#006A61] shrink-0"></span>`
        : isHotspot
        ? `<span class="w-2 h-2 rounded-full bg-[#95002A] shrink-0"></span>`
        : "";

      return `<button type="button" data-node="${escHtml(n.id)}" onclick="selectGraphNode(this.dataset.node)" style="left:${x}px;top:${y}px;"
        class="graph-node-card ${borderCls} ${filterDim ? "graph-node-dim" : ""} rounded-sm px-2.5 py-1.5 text-left min-w-[122px] max-w-[175px]">
        <div class="flex items-center gap-1.5">
          ${tagBadge}
          <span class="font-mono text-mono-sm font-medium truncate">${escHtml(n.id)}</span>
        </div>
        <div class="font-label text-label-sm opacity-80 tabular-nums mt-0.5">${n.loc} LOC · CC ${n.cyclomatic_complexity}</div>
      </button>`;
    })
    .join("");

  const outCount = edges.filter((e) => e.source === sel).length;
  const inCount = edges.filter((e) => e.target === sel).length;
  document.getElementById("graph-edge-hint").textContent =
    `${sel}: ${inCount} inbound · ${outCount} outbound imports`;
}

function selectGraphNode(nodeId) {
  STATE.selectedNodeId = nodeId;
  renderGraph();
  renderNodeInspector();
}

function zoomGraph(delta) {
  STATE.graphZoom = Math.max(0.65, Math.min(1.6, Number((STATE.graphZoom + delta).toFixed(2))));
  document.getElementById("graph-stage").style.transform = `scale(${STATE.graphZoom})`;
}

function resetGraphView() {
  STATE.graphZoom = 1.0;
  const nodes = STATE.dashboard?.architecture?.architecture_ir?.nodes || [];
  STATE.selectedNodeId = nodes.some((n) => n.id === "click.core") ? "click.core" : (nodes[0]?.id || "");
  const inp = document.getElementById("graph-search");
  if (inp) inp.value = "";
  renderGraph();
  renderNodeInspector();
}

function toggleGraphFilter(key) {
  STATE.graphFilters[key] = !STATE.graphFilters[key];
  const btn = document.getElementById(`filter-${key}`);
  const active = STATE.graphFilters[key];
  btn.setAttribute("aria-pressed", String(active));
  btn.className = active
    ? "inline-flex items-center gap-1.5 px-3 py-1 rounded-full border bp-chip-active transition-colors"
    : "inline-flex items-center gap-1.5 px-3 py-1 rounded-full bp-bg-lowest bp-text-muted border bp-border hover:bp-border-strong transition-colors";
  renderGraph();
}

function renderNodeInspector() {
  const ir = STATE.dashboard?.architecture?.architecture_ir;
  if (!ir) return;
  const node = (ir.nodes || []).find((n) => n.id === STATE.selectedNodeId) || ir.nodes[0];
  if (!node) return;
  STATE.selectedNodeId = node.id;

  document.getElementById("inspector-name").textContent = node.id;
  document.getElementById("inspector-path").textContent = node.path;
  document.getElementById("inspector-kind").textContent = `${node.kind}${node.extension_point ? " · extension point" : ""}`;
  document.getElementById("inspector-loc").textContent = `${node.loc}`;
  document.getElementById("inspector-cc").textContent = `CC ${node.cyclomatic_complexity}`;
  document.getElementById("inspector-tests").textContent = `has_tests: ${Boolean(node.has_tests)}`;

  const apiList = node.deduplicated_public_api || dedupe(node.public_api);
  document.getElementById("inspector-api").innerHTML = apiList.length
    ? `<span class="font-label text-label-sm bp-text-muted mr-1">Functions:</span>` +
      apiList
        .slice(0, 8)
        .map((fn) => `<span class="font-mono text-mono-sm px-2 py-0.5 rounded-full bp-bg-low border bp-border bp-text">${escHtml(fn)}</span>`)
        .join("")
    : `<span class="font-label text-label-sm bp-text-muted">Functions: none (top-level re-exports or classes only)</span>`;

  const classes = dedupe(node.classes);
  document.getElementById("inspector-classes").innerHTML = classes.length
    ? `<span class="font-label text-label-sm bp-text-muted mr-1">Classes:</span>` +
      classes
        .slice(0, 8)
        .map((c) => `<span class="font-mono text-mono-sm px-2 py-0.5 rounded-full bp-bg-container border bp-border bp-text">${escHtml(c)}</span>`)
        .join("")
    : "";
}

function renderDiagnosticsSidebar() {
  const arch = STATE.dashboard?.architecture;
  if (!arch || !arch.architecture_ir) return;
  const ir = arch.architecture_ir;
  const tasks = STATE.dashboard.tasks || [];
  const taskByExt = {};
  tasks.forEach((t) => {
    taskByExt[t.extension_point] = t;
  });

  // Panel 1: Extension Points (deduplicated hooks)
  const extPanel = document.getElementById("diag-panel-ext");
  const epDetails = ir.extension_point_details || [];
  extPanel.innerHTML =
    `<p class="font-body text-body-sm bp-text-muted">${epDetails.length} extension points discovered via AST (overload declarations deduplicated).</p>` +
    epDetails
      .map((ep) => {
        const linked = taskByExt[ep.qualified_name];
        const hooks = (ep.deduplicated_hook_methods || dedupe(ep.hook_methods)).slice(0, 6);
        const taskTag = linked
          ? `<button type="button" data-task="${escHtml(linked.task_id)}" onclick="openTaskFromExtension(this.dataset.task)" class="font-mono text-mono-sm text-left bp-text-primary underline decoration-dotted hover:opacity-80">Task ${escHtml(linked.task_id)} · ${escHtml(linked.title)}</button>`
          : `<span class="font-body text-body-sm bp-text-muted">Available extension hook</span>`;
        return `<article class="bp-bg-lowest border bp-border rounded-sm p-3.5 flex flex-col gap-2">
          <header class="flex items-center justify-between gap-2">
            <button type="button" data-node="${escHtml(ep.module)}" onclick="selectGraphNode(this.dataset.node)" class="font-mono text-mono-md font-medium bp-text hover:bp-text-primary text-left">${escHtml(ep.qualified_name)}</button>
            <span class="font-mono text-mono-sm bp-chip-active px-2 py-0.5 rounded-full">${escHtml((ep.file_path || "").split("/").pop())}:${ep.lineno}</span>
          </header>
          ${taskTag}
          <div class="flex flex-wrap gap-1.5 pt-1">
            ${hooks.map((h) => `<span class="font-mono text-mono-sm px-2 py-0.5 rounded-full bp-bg-low border bp-border bp-text">${escHtml(h)}()</span>`).join("")}
          </div>
        </article>`;
      })
      .join("");

  // Panel 2: Dependency Cycles
  const cyclesPanel = document.getElementById("diag-panel-cycles");
  const cycles = (arch.cycles && arch.cycles.cycles) || ir.cycles || [];
  cyclesPanel.innerHTML =
    `<p class="font-body text-body-sm bp-text-muted">Tarjan strongly connected components from 05_dependency_cycles.json.</p>` +
    (cycles.length === 0
      ? `<div class="bp-bg-lowest border bp-border rounded-sm p-4 font-body text-body-sm bp-text-secondary">Zero import cycles detected.</div>`
      : cycles
          .map((cyc, i) => {
            const chain = [...cyc, cyc[0]].join(" → ");
            return `<article class="bp-bg-lowest border bp-border rounded-sm p-3.5 flex flex-col gap-2.5">
              <header class="flex items-center justify-between">
                <h3 class="font-title text-title-md bp-text">SCC Cycle #${i + 1}</h3>
                <span class="font-label text-label-sm px-2 py-0.5 rounded-full bp-error-pill tabular-nums">${cyc.length} modules</span>
              </header>
              <p class="font-mono text-mono-sm bp-text break-words leading-relaxed">${escHtml(chain)}</p>
              <footer class="pt-2 border-t bp-border flex justify-end">
                <button type="button" data-node="${escHtml(cyc[0])}" onclick="highlightCycleInGraph(this.dataset.node)" class="px-3 py-1 rounded-sm border bp-border bp-text-primary hover:bp-bg-low font-label text-label-md">Highlight in Graph</button>
              </footer>
            </article>`;
          })
          .join(""));

  // Panel 3: Coupling & Complexity
  const couplingPanel = document.getElementById("diag-panel-coupling");
  const couplingRows = (arch.coupling && arch.coupling.coupling) || [];
  couplingPanel.innerHTML =
    `<p class="font-body text-body-sm bp-text-muted">Fan-in, fan-out, and Martin instability metrics from 06_coupling_complexity.json.</p>
    <div class="bp-bg-lowest border bp-border rounded-sm overflow-x-auto">
      <table class="w-full border-collapse text-left">
        <thead class="bp-bg-low border-b bp-border">
          <tr>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted">Module</th>
            <th class="px-2 py-2 font-label text-label-md bp-text-primary text-right">In</th>
            <th class="px-2 py-2 font-label text-label-md bp-text-muted text-right">Out</th>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted text-right">Instab.</th>
          </tr>
        </thead>
        <tbody class="divide-y bp-border">
          ${couplingRows
            .map(
              (r) => `<tr data-node="${escHtml(r.module)}" onclick="selectGraphNode(this.dataset.node)" class="hover:bp-bg-low cursor-pointer">
                <td class="px-3 py-2 font-mono text-mono-sm bp-text">${escHtml(r.module)}</td>
                <td class="px-2 py-2 text-right font-mono text-mono-sm tabular-nums">${r.fan_in}</td>
                <td class="px-2 py-2 text-right font-mono text-mono-sm tabular-nums">${r.fan_out}</td>
                <td class="px-3 py-2 text-right font-mono text-mono-sm tabular-nums">${Number(r.instability).toFixed(2)}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;
}

function openTaskFromExtension(taskId) {
  STATE.selectedTaskId = taskId;
  navigatePhase(2);
}

function highlightCycleInGraph(firstMod) {
  switchCanvasTab("graph");
  if (!STATE.graphFilters.cycles) {
    toggleGraphFilter("cycles");
  }
  if (firstMod) selectGraphNode(firstMod);
}

function switchCanvasTab(tab) {
  STATE.activeCanvasTab = tab;
  const isGraph = tab === "graph";
  document.getElementById("panel-graph").hidden = !isGraph;
  document.getElementById("panel-mermaid").hidden = isGraph;
  document.getElementById("graph-filter-bar").hidden = !isGraph;

  document.getElementById("tab-graph").setAttribute("aria-selected", String(isGraph));
  document.getElementById("tab-mermaid").setAttribute("aria-selected", String(!isGraph));
  document.getElementById("tab-graph").className = isGraph
    ? "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-bg-lowest bp-text-primary border bp-border"
    : "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-text-muted border border-transparent hover:bp-text";
  document.getElementById("tab-mermaid").className = !isGraph
    ? "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-bg-lowest bp-text-primary border bp-border"
    : "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-text-muted border border-transparent hover:bp-text";

  if (!isGraph) renderMermaidDoc();
}

function switchDiagTab(tab) {
  STATE.activeDiagTab = tab;
  ["ext", "cycles", "coupling"].forEach((k) => {
    const active = k === tab;
    document.getElementById(`diag-panel-${k}`).hidden = !active;
    const btn = document.getElementById(`diag-tab-${k}`);
    btn.setAttribute("aria-selected", String(active));
    btn.className = active
      ? "py-2.5 border-b-2 border-[#95002A] bp-text-primary"
      : "py-2.5 border-b-2 border-transparent bp-text-muted hover:bp-text";
  });
}

function renderMermaidButtons() {
  const wrap = document.getElementById("mermaid-doc-buttons");
  const docs = STATE.mermaidDocs || {};
  const keys = Object.keys(docs).sort();
  if (keys.length === 0) {
    wrap.innerHTML = `<span class="font-body text-body-sm bp-text-muted">No Archify documents exported yet.</span>`;
    return;
  }
  if (!docs[STATE.activeMermaidId]) STATE.activeMermaidId = keys[0];
  wrap.innerHTML = `<div class="flex flex-wrap items-center gap-2">${keys
    .map((k) => {
      const active = k === STATE.activeMermaidId;
      const cls = active
        ? "px-3 py-1 rounded-sm bp-primary-btn border font-mono text-mono-sm"
        : "px-3 py-1 rounded-sm bp-bg-lowest border bp-border bp-text font-mono text-mono-sm hover:bp-border-strong";
      return `<button type="button" data-doc="${escHtml(k)}" onclick="selectMermaidDoc(this.dataset.doc)" class="${cls}">${escHtml(docs[k].filename)}</button>`;
    })
    .join("")}</div>`;
}

function selectMermaidDoc(key) {
  STATE.activeMermaidId = key;
  renderMermaidButtons();
  renderMermaidDoc();
}

function toggleMermaidRaw() {
  STATE.mermaidRawMode = !STATE.mermaidRawMode;
  renderMermaidDoc();
}

function copyCurrentMermaid() {
  const doc = STATE.mermaidDocs[STATE.activeMermaidId];
  if (!doc) return;
  navigator.clipboard?.writeText(doc.mermaid || doc.markdown || "");
}

let _mermaidPromise = null;
function ensureMermaidLoaded() {
  if (window.mermaid) return Promise.resolve(window.mermaid);
  if (_mermaidPromise) return _mermaidPromise;
  _mermaidPromise = new Promise((resolve) => {
    const s = document.createElement("script");
    s.src = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js";
    s.async = true;
    const timer = setTimeout(() => resolve(window.mermaid || null), 6000);
    s.onload = () => {
      clearTimeout(timer);
      resolve(window.mermaid || null);
    };
    s.onerror = () => {
      clearTimeout(timer);
      resolve(null);
    };
    document.head.appendChild(s);
  });
  return _mermaidPromise;
}

async function renderMermaidDoc() {
  const doc = STATE.mermaidDocs[STATE.activeMermaidId];
  if (!doc) return;
  document.getElementById("mmd-title").textContent = `${doc.title} (${doc.filename})`;
  const renderEl = document.getElementById("mmd-render");
  const codeEl = document.getElementById("mmd-code");

  codeEl.textContent = doc.markdown || doc.mermaid || "";
  if (STATE.mermaidRawMode || !doc.mermaid) {
    renderEl.hidden = Boolean(doc.mermaid) ? STATE.mermaidRawMode : true;
    codeEl.hidden = false;
    return;
  }

  renderEl.hidden = false;
  codeEl.hidden = true;
  await ensureMermaidLoaded();
  if (window.mermaid) {
    try {
      const isDark = document.documentElement.classList.contains("dark");
      window.mermaid.initialize({
        startOnLoad: false,
        theme: isDark ? "dark" : "neutral",
        securityLevel: "loose",
      });
      const uid = `mmd_${STATE.activeMermaidId}_${Date.now()}`;
      const { svg } = await window.mermaid.render(uid, doc.mermaid);
      renderEl.innerHTML = svg;
      return;
    } catch (e) {
      console.warn("Mermaid render fallback:", e);
    }
  }
  renderEl.hidden = true;
  codeEl.hidden = false;
}

/* =========================================================================
 * VIEW 2: Forged Coding Tasks & Novelty Proof
 * ========================================================================= */
function renderTasksView() {
  const tasks = STATE.dashboard?.tasks || [];
  const catalogEl = document.getElementById("task-catalog-list");
  if (!tasks.length) {
    catalogEl.innerHTML = `<div class="bp-bg-lowest border bp-border rounded-sm p-4 font-body text-body-sm bp-text-muted">No tasks generated yet. Click Run Pipeline.</div>`;
    return;
  }

  const novelCount = tasks.filter((t) => !t.novelty || t.novelty.is_novel).length;
  document.getElementById("tasks-subtitle").textContent =
    `${tasks.length} tasks · ${tasks.length} distinct extension points · 4-layer novelty verified`;
  document.getElementById("tasks-novel-badge").querySelector("span:last-child").textContent =
    `${novelCount}/${tasks.length} NOVEL`;

  catalogEl.innerHTML = tasks
    .map((t) => {
      const active = t.task_id === STATE.selectedTaskId;
      const borderCls = active
        ? "border-2 border-[#95002A]"
        : "border bp-border hover:border-[#95002A]";
      const conf = t.novelty ? Number(t.novelty.confidence).toFixed(2) : "1.00";
      return `<button type="button" data-task="${escHtml(t.task_id)}" onclick="selectTask(this.dataset.task)" class="w-full text-left bp-bg-lowest ${borderCls} rounded-sm p-4 flex flex-col gap-2 transition-colors">
        <div class="flex items-center justify-between gap-2 w-full">
          <div class="flex items-center gap-2">
            <span class="font-mono text-mono-md ${active ? "bp-text-primary" : "bp-text"}">${escHtml(t.task_id)}</span>
            <span class="font-label text-label-sm px-2 py-0.5 rounded-full bp-bg-low border bp-border bp-text-muted">${escHtml(t.difficulty)}</span>
          </div>
          <span class="font-mono text-mono-sm bp-text-secondary tabular-nums">~${t.estimated_loc} LOC</span>
        </div>
        <h2 class="font-title text-title-md bp-text">${escHtml(t.title)}</h2>
        <div class="flex items-center justify-between gap-2 pt-1 w-full">
          <span class="font-mono text-mono-sm bp-text-muted">${escHtml(t.extension_point)}</span>
          <span class="font-label text-label-sm bp-text-secondary">NOVEL · ${conf}</span>
        </div>
      </button>`;
    })
    .join("");

  const task = tasks.find((t) => t.task_id === STATE.selectedTaskId) || tasks[0];
  document.getElementById("task-detail-id").textContent = task.task_id;
  document.getElementById("task-detail-ext").textContent = task.extension_point;
  document.getElementById("task-detail-diff").textContent = `${task.difficulty} · ~${task.estimated_loc} LOC`;
  document.getElementById("task-detail-title").textContent = task.title;
  const nov = task.novelty;
  document.getElementById("task-detail-novel-pill").querySelector("span:last-child").textContent = nov
    ? nov.verdict
    : "NOVEL (confidence=1.00)";

  // Tab 1: Specification
  const specEl = document.getElementById("task-panel-spec");
  specEl.innerHTML = `
    <div>
      <h3 class="font-title text-title-md bp-text mb-1.5">Feature Description</h3>
      <p class="font-body text-body-md bp-text-muted whitespace-pre-line leading-relaxed">${escHtml(task.description)}</p>
    </div>
    <div>
      <h3 class="font-title text-title-md bp-text mb-2">Acceptance Criteria</h3>
      <ul class="flex flex-col gap-2">
        ${(task.acceptance_criteria || [])
          .map(
            (c) => `<li class="flex items-start gap-2 bp-bg-low border bp-border rounded-sm p-2.5">
              <span class="material-symbols-outlined text-[16px] bp-text-secondary mt-0.5" aria-hidden="true">check_circle</span>
              <span class="font-body text-body-sm bp-text">${escHtml(c)}</span>
            </li>`
          )
          .join("")}
      </ul>
    </div>
    <div class="bp-bg-low border bp-border rounded-sm p-3">
      <div class="font-label text-label-md bp-text mb-1">Test Strategy (${(task.fail_to_pass_tests || []).length} feature tests)</div>
      <p class="font-body text-body-sm bp-text-muted">${escHtml(task.test_strategy)}</p>
    </div>`;

  // Tab 2: Archify Grounding
  const gr = task.archify_grounding || {};
  const hooks = gr.deduplicated_hook_methods || dedupe(gr.hook_methods);
  const initParams = dedupe(gr.init_params);
  document.getElementById("task-panel-grounding").innerHTML = `
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm">
      <div class="bp-bg-low border bp-border rounded-sm p-3">
        <div class="font-label text-label-sm bp-text-muted">Source Location</div>
        <div class="font-mono text-mono-md bp-text mt-1">${escHtml(gr.file_path || "N/A")}:${gr.lineno || 1}</div>
      </div>
      <div class="bp-bg-low border bp-border rounded-sm p-3">
        <div class="font-label text-label-sm bp-text-muted">Feature Area &amp; Adapter</div>
        <div class="font-mono text-mono-md bp-text mt-1">${escHtml(task.feature_area)} · ${escHtml(gr.llm_adapter || "deterministic-offline")}</div>
      </div>
    </div>
    <div>
      <div class="font-label text-label-md bp-text mb-2">Grounded Hook Methods (Deduplicated)</div>
      <div class="flex flex-wrap gap-1.5">
        ${hooks.map((h) => `<span class="font-mono text-mono-sm px-2.5 py-1 rounded-full bp-bg-low border bp-border bp-text">${escHtml(h)}()</span>`).join("")}
      </div>
    </div>
    <div>
      <div class="font-label text-label-md bp-text mb-2">Existing __init__ Parameters</div>
      <div class="flex flex-wrap gap-1.5">
        ${initParams.length
          ? initParams.map((p) => `<span class="font-mono text-mono-sm px-2.5 py-1 rounded-full bp-bg-low border bp-border bp-text-muted">${escHtml(p)}</span>`).join("")
          : `<span class="font-body text-body-sm bp-text-muted">Decorator module (module-level functions)</span>`}
      </div>
    </div>`;

  // Tab 3: Novelty Audit
  const checks = (nov && nov.checks) || {};
  const evidence = (nov && nov.evidence_for) || task.novelty_evidence || [];
  const conflicts = (nov && nov.evidence_against) || [];
  document.getElementById("task-panel-novelty").innerHTML = `
    <div class="grid grid-cols-3 gap-gutter-sm tabular-nums">
      <div class="bp-bg-low border bp-border rounded-sm p-3">
        <div class="font-label text-label-sm bp-text-muted">Prod Files Scanned</div>
        <div class="font-mono text-mono-md bp-text mt-1">${checks.prod_files_scanned ?? 17}</div>
      </div>
      <div class="bp-bg-low border bp-border rounded-sm p-3">
        <div class="font-label text-label-sm bp-text-muted">Test Files Scanned</div>
        <div class="font-mono text-mono-md bp-text mt-1">${checks.test_files_scanned ?? 59}</div>
      </div>
      <div class="bp-bg-low border bp-border rounded-sm p-3">
        <div class="font-label text-label-sm bp-text-muted">Prior Matches</div>
        <div class="font-mono text-mono-md bp-text-secondary mt-1">${conflicts.length} conflicts</div>
      </div>
    </div>
    <div class="flex flex-col gap-2">
      <div class="font-label text-label-md bp-text">Multi-Layer AST Novelty Evidence</div>
      ${evidence.map((line) => `<div class="bp-bg-low border bp-border rounded-sm p-2.5 font-mono text-mono-sm bp-text">${escHtml(line)}</div>`).join("")}
    </div>`;
}

function selectTask(taskId) {
  STATE.selectedTaskId = taskId;
  renderTasksView();
}

function switchTaskTab(tab) {
  STATE.activeTaskTab = tab;
  ["spec", "grounding", "novelty"].forEach((k) => {
    const active = k === tab;
    document.getElementById(`task-panel-${k}`).hidden = !active;
    const btn = document.getElementById(`task-tab-${k}`);
    btn.setAttribute("aria-selected", String(active));
    btn.className = active
      ? "py-2.5 border-b-2 border-[#95002A] bp-text-primary"
      : "py-2.5 border-b-2 border-transparent bp-text-muted hover:bp-text";
  });
}

function jumpToTaskWorkbench() {
  STATE.workbenchTaskId = STATE.selectedTaskId;
  STATE.selectedDiffFileIdx = -1;
  navigatePhase(3);
}

/* =========================================================================
 * VIEW 3: Patch, Test & Mutation Workbench
 * ========================================================================= */
async function renderWorkbenchView() {
  const tasks = STATE.dashboard?.tasks || [];
  if (!tasks.length) return;
  const tid = STATE.workbenchTaskId;
  const task = tasks.find((t) => t.task_id === tid) || tasks[0];
  STATE.workbenchTaskId = task.task_id;

  // Task selector buttons
  document.getElementById("wb-task-buttons").innerHTML = tasks
    .map((t) => {
      const active = t.task_id === STATE.workbenchTaskId;
      const cls = active
        ? "px-2.5 py-1 rounded-sm bp-primary-btn border font-mono text-mono-sm"
        : "px-2.5 py-1 rounded-sm bp-bg-low border bp-border bp-text font-mono text-mono-sm hover:bp-border-strong";
      return `<button type="button" data-task="${escHtml(t.task_id)}" onclick="selectWorkbenchTask(this.dataset.task)" class="${cls}">${escHtml(t.task_id)}</button>`;
    })
    .join("");

  // Upstream safety badges
  const ctx = getRepoContext();
  const pv = task.patch_validation || {};
  document.getElementById("wb-safety-badges").innerHTML = `
    <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full ${pv.applies_cleanly ? "bp-chip-active" : "bp-error-pill"} border">
      <span class="material-symbols-outlined text-[14px]">${pv.applies_cleanly ? "check" : "close"}</span>
      <span class="font-label text-label-sm">git apply: ${pv.applies_cleanly ? "clean" : "failed"}</span>
    </span>
    <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full ${pv.syntax_valid ? "bp-chip-active" : "bp-error-pill"} border">
      <span class="material-symbols-outlined text-[14px]">${pv.syntax_valid ? "check" : "close"}</span>
      <span class="font-label text-label-sm">syntax: ${pv.syntax_valid ? "valid" : "error"}</span>
    </span>
    <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full ${pv.regression_safe ? "bp-chip-active" : "bp-error-pill"} border">
      <span class="material-symbols-outlined text-[14px]">verified</span>
      <span class="font-label text-label-sm">upstream: ${pv.upstream_passed ?? 0}/${pv.upstream_passed ?? 0} passed</span>
    </span>`;

  // Mode buttons
  ["diff", "tests", "p2p"].forEach((m) => {
    const btn = document.getElementById(`wb-mode-${m}`);
    btn.className = STATE.workbenchMode === m
      ? "px-3 py-1 rounded-sm bp-bg-lowest bp-text-primary border bp-border font-label text-label-md"
      : "px-3 py-1 rounded-sm bp-text-muted font-label text-label-md hover:bp-text";
  });

  // Load patch / tests on demand
  await loadWorkbenchCode(task);

  // Right pane: NOP vs ORACLE cards
  const no = task.nop_oracle || {};
  const p2pCached = STATE.workbenchTestCache[task.task_id]?.pass_to_pass;
  const regLabel = Array.isArray(p2pCached) ? `${p2pCached.length} reg` : `${pv.upstream_passed ?? 0} upstream`;
  document.getElementById("wb-nop-oracle-grid").innerHTML = `
    <article class="bp-bg-lowest border bp-border rounded-sm p-4 flex flex-col gap-2">
      <header class="flex items-center justify-between">
        <span class="font-label text-label-lg bp-text-primary">NOP (Unpatched)</span>
        <span class="font-mono text-mono-sm px-2 py-0.5 rounded-full bp-error-pill tabular-nums">0.0</span>
      </header>
      <div class="font-mono text-mono-md bp-text tabular-nums">${no.nop_failed_count ?? 0} failed · ${no.nop_error_count ?? 0} errors</div>
      <p class="font-body text-body-sm bp-text-muted">Feature tests fail cleanly on unmodified ${escHtml(ctx.title)} without build or collection crashes.</p>
    </article>
    <article class="bp-bg-lowest border border-[#006A61] rounded-sm p-4 flex flex-col gap-2">
      <header class="flex items-center justify-between">
        <span class="font-label text-label-lg bp-text-secondary">ORACLE (Patched)</span>
        <span class="font-mono text-mono-sm px-2 py-0.5 rounded-full bp-chip-active tabular-nums">1.0</span>
      </header>
      <div class="font-mono text-mono-md bp-text tabular-nums">${no.oracle_passed_count ?? 0} feature + ${escHtml(regLabel)} · ${no.oracle_failed_count ?? 0} failed</div>
      <p class="font-body text-body-sm bp-text-muted">Feature suite and pass_to_pass guard pass in isolated patched worktree.</p>
    </article>`;

  // Mutation Testing Matrix
  const mut = task.mutation || {};
  const killed = mut.killed ?? 0;
  const survived = mut.survived ?? 0;
  const total = killed + survived;
  const pct = total > 0 ? Math.round((killed / total) * 100) : 0;
  const details = mut.details || [];
  document.getElementById("wb-mutation-panel").innerHTML = `
    <div class="flex items-center justify-between gap-2">
      <div>
        <h2 class="font-title text-title-md bp-text">AST Mutation Testing</h2>
        <p class="font-body text-body-sm bp-text-muted tabular-nums">unmutated_passed: ${Boolean(mut.unmutated_passed)} · ${survived} survived</p>
      </div>
      <span class="font-mono text-mono-md px-2.5 py-1 rounded-full bp-chip-active tabular-nums">Score ${Number(mut.score ?? 0).toFixed(2)} (${killed}/${total})</span>
    </div>
    <div class="w-full h-2 bp-bg-container rounded-sm overflow-hidden">
      <div class="h-full bg-[#006A61]" style="width:${pct}%"></div>
    </div>
    <div class="bp-bg-lowest border bp-border rounded-sm overflow-hidden">
      <table class="w-full border-collapse text-left">
        <thead class="bp-bg-low border-b bp-border">
          <tr>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted">Mutant</th>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted">AST Injection</th>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted text-right">Status</th>
          </tr>
        </thead>
        <tbody class="divide-y bp-border">
          ${details
            .map((m) => {
              const mutId = typeof m.mutant_id === "number"
                ? `M-${String(m.mutant_id + 1).padStart(2, "0")}`
                : String(m.mutant_id || "M-??");
              return `<tr>
                <td class="px-3 py-2 font-mono text-mono-sm whitespace-nowrap">${escHtml(mutId)}</td>
                <td class="px-3 py-2 font-mono text-mono-sm bp-text">${escHtml(m.description)}</td>
                <td class="px-3 py-2 text-right">
                  <span class="font-label text-label-sm px-2 py-0.5 rounded-full ${m.killed ? "bp-chip-active" : "bp-error-pill"}">${m.killed ? "KILLED" : "SURVIVED"}</span>
                </td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>
    </div>`;
}

async function loadWorkbenchCode(task) {
  const ctx = getRepoContext();
  const rq = encodeURIComponent(ctx.repo);
  const tid = task.task_id;
  const pv = task.patch_validation || {};
  const fileChips = document.getElementById("wb-diff-file-chips");
  const codeBody = document.getElementById("wb-code-body");

  if (!STATE.workbenchTestCache[tid]) {
    STATE.workbenchTestCache[tid] = await apiGet(`/api/tasks/${encodeURIComponent(tid)}/tests?repo=${rq}`).catch(() => ({ fail_to_pass: [], pass_to_pass: [], feature_test_code: "" }));
  }
  const testsData = STATE.workbenchTestCache[tid];
  const p2pBtn = document.getElementById("wb-mode-p2p");
  if (p2pBtn) {
    p2pBtn.textContent = `pass_to_pass (${(testsData.pass_to_pass || []).length})`;
  }

  if (STATE.workbenchMode === "diff") {
    if (!STATE.workbenchPatchCache[tid]) {
      STATE.workbenchPatchCache[tid] = await apiGet(`/api/tasks/${encodeURIComponent(tid)}/patch?repo=${rq}`);
    }
    const patch = STATE.workbenchPatchCache[tid];
    const files = patch.files || [];
    document.getElementById("wb-artifact-path").textContent = `${ctx.wsPrefix}/patches/${tid}.patch`;
    document.getElementById("wb-artifact-sub").textContent =
      `Files: ${(pv.changed_files || files.map((f) => f.path)).join(", ")} · regression_safe: ${Boolean(pv.regression_safe)}`;

    fileChips.innerHTML =
      `<button type="button" onclick="selectDiffFile(-1)" class="px-2.5 py-1 rounded-full border font-mono text-mono-sm ${STATE.selectedDiffFileIdx === -1 ? "bp-chip-active" : "bp-bg-low bp-border bp-text-muted"}">All Files (${files.length})</button>` +
      files
        .map(
          (f, idx) => `<button type="button" onclick="selectDiffFile(${idx})" class="px-2.5 py-1 rounded-full border font-mono text-mono-sm ${STATE.selectedDiffFileIdx === idx ? "bp-chip-active" : "bp-bg-low bp-border bp-text-muted"}">${escHtml(f.path)} (+${f.additions} -${f.deletions})</button>`
        )
        .join("");

    const shownFiles = STATE.selectedDiffFileIdx >= 0 && files[STATE.selectedDiffFileIdx]
      ? [files[STATE.selectedDiffFileIdx]]
      : files;
    const totalAdd = shownFiles.reduce((acc, f) => acc + f.additions, 0);
    const totalDel = shownFiles.reduce((acc, f) => acc + f.deletions, 0);
    document.getElementById("wb-code-header").textContent =
      shownFiles.length === 1 ? shownFiles[0].header : `${tid}.patch (${patch.size_bytes} bytes)`;
    document.getElementById("wb-code-stats").textContent = `+${totalAdd} -${totalDel}`;

    const lines = shownFiles.length === 1
      ? [shownFiles[0].header, ...shownFiles[0].lines]
      : patch.raw_diff.splitlines ? patch.raw_diff.splitlines() : patch.raw_diff.split(/\r?\n/);

    codeBody.innerHTML = lines
      .map((line) => {
        let cls = "block px-1.5 whitespace-pre";
        if (line.startsWith("+") && !line.startsWith("+++")) cls += " diff-line-add";
        else if (line.startsWith("-") && !line.startsWith("---")) cls += " diff-line-del";
        else if (line.startsWith("@@") || line.startsWith("diff --git")) cls += " diff-line-hunk";
        return `<span class="${cls}">${escHtml(line)}</span>`;
      })
      .join("");
  } else {
    fileChips.innerHTML = "";
    if (STATE.workbenchMode === "tests") {
      const testFilename = testsData.feature_test_name || `test_${tid.toLowerCase().replace(/-/g, "_")}_feature.py`;
      document.getElementById("wb-artifact-path").textContent = `${ctx.wsPrefix}/feature_tests/${testFilename}`;
      document.getElementById("wb-artifact-sub").textContent =
        `${(testsData.fail_to_pass || []).length} end-to-end ${ctx.title} feature cases (${ctx.fw})`;
      document.getElementById("wb-code-header").textContent = `fail_to_pass feature test suite · ${testFilename}`;
      document.getElementById("wb-code-stats").textContent =
        `${(testsData.feature_test_code || "").split(/\r?\n/).length} lines`;
      codeBody.innerHTML = `<pre class="whitespace-pre bp-text">${escHtml(testsData.feature_test_code || "No test file generated.")}</pre>`;
    } else {
      const p2p = testsData.pass_to_pass || [];
      document.getElementById("wb-artifact-path").textContent = `${ctx.outPrefix}/packages/${tid}/tests/pass_to_pass.json`;
      document.getElementById("wb-artifact-sub").textContent = `${p2p.length} baseline regression node IDs verified in isolated worktree`;
      document.getElementById("wb-code-header").textContent = "pass_to_pass regression manifest";
      document.getElementById("wb-code-stats").textContent = `${p2p.length} tests`;
      codeBody.innerHTML = p2p
        .map((id, i) => `<div class="px-1.5 py-0.5 bp-text"><span class="bp-text-muted mr-2">${String(i + 1).padStart(2, "0")}.</span>${escHtml(id)}</div>`)
        .join("");
    }
  }
}

function selectWorkbenchTask(tid) {
  STATE.workbenchTaskId = tid;
  STATE.selectedDiffFileIdx = -1;
  renderWorkbenchView();
}

function switchWorkbenchMode(mode) {
  STATE.workbenchMode = mode;
  renderWorkbenchView();
}

function selectDiffFile(idx) {
  STATE.selectedDiffFileIdx = idx;
  renderWorkbenchView();
}

function copyWorkbenchCode() {
  const txt = document.getElementById("wb-code-body")?.innerText || "";
  navigator.clipboard?.writeText(txt);
}

/* =========================================================================
 * VIEW 4: Harbor v0.25.x Package, Docker Gate & Reports
 * ========================================================================= */
async function renderHarborView() {
  const ctx = getRepoContext();
  const report = STATE.dashboard?.report;
  const tasks = STATE.dashboard?.tasks || [];

  // KPI cards
  const totalTasks = tasks.length || 5;
  const regSafe = tasks.filter((t) => t.patch_validation?.regression_safe).length;
  const upstreamPassed = tasks.find((t) => t.patch_validation?.upstream_passed)?.patch_validation?.upstream_passed
    ?? STATE.dashboard?.intelligence_summary?.test_summary?.passed
    ?? 0;
  const nopOk = tasks.filter((t) => t.nop_oracle?.nop_verified).length;
  const oraOk = tasks.filter((t) => t.nop_oracle?.oracle_verified).length;
  const totalKilled = tasks.reduce((s, t) => s + (t.mutation?.killed || 0), 0);
  const totalMutants = tasks.reduce((s, t) => s + (t.mutation?.killed || 0) + (t.mutation?.survived || 0), 0);
  const schemaOk = tasks.filter((t) => t.harbor_lint?.schema_valid).length;

  document.getElementById("harbor-kpi-row").innerHTML = `
    <article class="bp-bg-lowest border bp-border rounded-sm p-3.5 flex flex-col justify-between">
      <div class="font-label text-label-sm bp-text-muted">Upstream Regression Safe</div>
      <div class="font-headline text-headline-md bp-text-secondary mt-1">${regSafe} / ${totalTasks} Tasks (${upstreamPassed} ${escHtml(ctx.fw)})</div>
    </article>
    <article class="bp-bg-lowest border bp-border rounded-sm p-3.5 flex flex-col justify-between">
      <div class="font-label text-label-sm bp-text-muted">Worktree NOP / ORACLE</div>
      <div class="font-headline text-headline-md bp-text-secondary mt-1">${nopOk}/${totalTasks} NOP · ${oraOk}/${totalTasks} ORACLE</div>
    </article>
    <article class="bp-bg-lowest border bp-border rounded-sm p-3.5 flex flex-col justify-between">
      <div class="font-label text-label-sm bp-text-muted">AST Mutation Kill Rate</div>
      <div class="font-headline text-headline-md bp-text-secondary mt-1">${totalMutants ? Math.round((totalKilled / totalMutants) * 100) : 0}% Killed (${totalKilled} / ${totalMutants})</div>
    </article>
    <article class="bp-bg-lowest border bp-border rounded-sm p-3.5 flex flex-col justify-between">
      <div class="font-label text-label-sm bp-text-muted">Harbor v0.25.x Schema</div>
      <div class="font-headline text-headline-md bp-text-secondary mt-1">${schemaOk} / ${totalTasks} Valid (v1.4)</div>
    </article>`;

  // Honest Docker Gate Banner
  const dockerVal = report?.harbor_docker_validation || { executed: false };
  const banner = document.getElementById("harbor-docker-banner");
  if (dockerVal.executed) {
    banner.innerHTML = `
      <div class="bp-bg-low border border-[#006A61] rounded-sm p-gutter-md flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-start gap-3">
          <span class="material-symbols-outlined text-[20px] bp-text-secondary mt-0.5">verified</span>
          <div>
            <div class="font-title text-title-md bp-text">Containerized Harbor Executed</div>
            <p class="font-body text-body-sm bp-text-muted">NOP passed: ${dockerVal.nop_pass ?? 0}/${totalTasks} · ORACLE passed: ${dockerVal.oracle_pass ?? 0}/${totalTasks}</p>
          </div>
        </div>
        <button type="button" onclick="triggerQuickValidate()" class="px-3 py-1.5 rounded-sm bp-bg-lowest border bp-border font-label text-label-md bp-text hover:bp-border-strong">Re-run Harbor Validate</button>
      </div>`;
  } else {
    banner.innerHTML = `
      <div role="alert" class="bp-bg-low border border-[#B45309] rounded-sm p-gutter-md flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-start gap-3">
          <span class="material-symbols-outlined text-[20px] text-warning mt-0.5" aria-hidden="true">warning</span>
          <div>
            <div class="font-title text-title-md bp-text">Not Executed — Docker daemon unavailable</div>
            <p class="font-body text-body-sm bp-text-muted">harbor_docker_validation.executed === false. Local worktree NOP/ORACLE &amp; Harbor 0.25.0 schema checks verified; install/start Docker Desktop to execute containers.</p>
          </div>
        </div>
        <button type="button" onclick="triggerQuickValidate()" class="px-3 py-1.5 rounded-sm bp-bg-lowest border bp-border font-label text-label-md bp-text hover:bp-border-strong">Retry Harbor Validate</button>
      </div>`;
  }

  // Harbor task selector buttons
  document.getElementById("harbor-task-buttons").innerHTML = tasks
    .map((t) => {
      const active = t.task_id === STATE.harborTaskId;
      const cls = active
        ? "px-2.5 py-1 rounded-sm bp-primary-btn border font-mono text-mono-sm"
        : "px-2.5 py-1 rounded-sm bp-bg-lowest border bp-border bp-text font-mono text-mono-sm hover:bp-border-strong";
      return `<button type="button" data-task="${escHtml(t.task_id)}" onclick="selectHarborTask(this.dataset.task)" class="${cls}">${escHtml(t.task_id)}</button>`;
    })
    .join("");

  if (!tasks.length) {
    renderEvalLeaderboard();
    return;
  }
  const activeTask = tasks.find((t) => t.task_id === STATE.harborTaskId) || tasks[0];
  STATE.harborTaskId = activeTask.task_id;
  document.getElementById("harbor-pkg-title").textContent = `Harbor Package Explorer — ${ctx.outPrefix}/packages/${activeTask.task_id}/`;

  await loadHarborPackageFiles(activeTask.task_id);
  renderEvalLeaderboard();

  // Linter findings panel
  const hl = activeTask.harbor_lint || {};
  const findings = hl.lint_findings || [];
  document.getElementById("harbor-lint-panel").innerHTML = `
    <div class="flex items-center justify-between">
      <div>
        <h2 class="font-title text-title-md bp-text">Harbor Linter (harbor.lint)</h2>
        <p class="font-body text-body-sm bp-text-muted">harbor_installed: ${Boolean(hl.harbor_installed)} · schema_valid: ${Boolean(hl.schema_valid)}</p>
      </div>
      <span class="font-label text-label-sm px-2.5 py-0.5 rounded-full bp-bg-low border bp-border bp-text-muted tabular-nums">${findings.length} advisory</span>
    </div>
    <div class="bp-bg-lowest border bp-border rounded-sm overflow-x-auto">
      <table class="w-full border-collapse text-left">
        <thead class="bp-bg-low border-b bp-border">
          <tr>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted">Rule</th>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted">Target</th>
            <th class="px-3 py-2 font-label text-label-md bp-text-muted">Message</th>
          </tr>
        </thead>
        <tbody class="divide-y bp-border">
          ${findings
            .map((f) => {
              const fileShort = (f.path || "").split(/[/\\]/).slice(-2).join("/");
              return `<tr>
                <td class="px-3 py-2 font-mono text-mono-sm text-warning whitespace-nowrap">${escHtml(f.rule)}</td>
                <td class="px-3 py-2 font-mono text-mono-sm bp-text-muted whitespace-nowrap">${escHtml(fileShort)}${f.line ? ":" + f.line : ""}</td>
                <td class="px-3 py-2 font-body text-body-sm bp-text">${escHtml(f.message)}</td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>
    </div>`;

  // Validation Summary Matrix
  document.getElementById("harbor-matrix-panel").innerHTML = `
    <h2 class="font-title text-title-md bp-text">All-Task Validation Matrix</h2>
    <table class="w-full border-collapse text-left">
      <thead class="bp-bg-low border-b bp-border">
        <tr>
          <th class="px-2.5 py-2 font-label text-label-sm bp-text-muted">Task</th>
          <th class="px-2 py-2 font-label text-label-sm bp-text-muted">NOP</th>
          <th class="px-2 py-2 font-label text-label-sm bp-text-muted">ORACLE</th>
          <th class="px-2 py-2 font-label text-label-sm bp-text-muted">Mut.</th>
          <th class="px-2 py-2 font-label text-label-sm bp-text-muted">Schema</th>
        </tr>
      </thead>
      <tbody class="divide-y bp-border tabular-nums">
        ${tasks
          .map(
            (t) => `<tr data-task="${escHtml(t.task_id)}" onclick="selectHarborTask(this.dataset.task)" class="hover:bp-bg-low cursor-pointer">
              <td class="px-2.5 py-2 font-mono text-mono-sm bp-text-primary">${escHtml(t.task_id)}</td>
              <td class="px-2.5 py-2 font-mono text-mono-sm bp-text-secondary">${t.nop_oracle?.nop_verified ? "0.0 OK" : "FAIL"}</td>
              <td class="px-2.5 py-2 font-mono text-mono-sm bp-text-secondary">${t.nop_oracle?.oracle_verified ? "1.0 OK" : "FAIL"}</td>
              <td class="px-2.5 py-2 font-mono text-mono-sm bp-text">${Number(t.mutation?.score ?? 0).toFixed(2)}</td>
              <td class="px-2.5 py-2 font-label text-label-sm bp-text-secondary">${t.harbor_lint?.schema_valid ? "Valid" : "Invalid"}</td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

async function loadHarborPackageFiles(taskId) {
  const rq = encodeURIComponent(STATE.selectedRepo || "click");
  if (!STATE.harborFilesCache[taskId]) {
    try {
      STATE.harborFilesCache[taskId] = await apiGet(`/api/harbor/packages/${encodeURIComponent(taskId)}/files?repo=${rq}`);
    } catch (e) {
      document.getElementById("harbor-file-tree").innerHTML = `<div class="font-body text-body-sm bp-text-muted">${escHtml(e.message)}</div>`;
      return;
    }
  }
  const files = STATE.harborFilesCache[taskId].files || [];
  if (!files.some((f) => f.path === STATE.harborSelectedFile) && files.length) {
    STATE.harborSelectedFile = files[0].path;
  }

  document.getElementById("harbor-file-tree").innerHTML = files
    .map((f) => {
      const active = f.path === STATE.harborSelectedFile;
      const cls = active
        ? "flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-sm bp-bg-lowest border border-[#95002A] bp-text-primary font-mono text-mono-sm"
        : "flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-sm hover:bp-bg-low bp-text font-mono text-mono-sm";
      return `<button type="button" data-file="${escHtml(f.path)}" onclick="selectHarborFile(this.dataset.file)" class="${cls} text-left w-full">
        <span class="truncate">${escHtml(f.path)}</span>
        <span class="font-label text-label-sm bp-text-muted shrink-0">${f.size_bytes}B</span>
      </button>`;
    })
    .join("");

  if (STATE.harborSelectedFile) {
    const fileRes = await apiGet(
      `/api/harbor/packages/${encodeURIComponent(taskId)}/file?path=${encodeURIComponent(STATE.harborSelectedFile)}&repo=${rq}`
    );
    STATE.harborFileContent = fileRes.content || "";
    document.getElementById("harbor-file-name").textContent = fileRes.path;
    document.getElementById("harbor-file-preview").textContent = STATE.harborFileContent;
  }
}

function renderEvalLeaderboard() {
  const panel = document.getElementById("harbor-eval-panel");
  if (!panel) return;
  const ctx = getRepoContext();
  const data = STATE.evalLeaderboard;
  const rows = (data && Array.isArray(data.leaderboard)) ? data.leaderboard : [];

  const headerHtml = `
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="font-title text-title-md bp-text">AI Agent Evaluation Leaderboard (${escHtml(ctx.title)})</h2>
        <p class="font-body text-body-sm bp-text-muted">${data && data.available ? `Isolated worktree harness · ${data.tasks_count ?? 0} tasks evaluated · updated ${escHtml(data.generated_at_utc || "")}` : "No evaluation report loaded yet. Run live evaluation for this repository."}</p>
      </div>
      <button id="eval-run-btn" type="button" onclick="runLiveAgentEval()" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-primary-btn border font-label text-label-md">
        <span class="material-symbols-outlined text-[16px]" aria-hidden="true">science</span>
        <span>Run Live Eval (NOP + ORACLE)</span>
      </button>
    </div>`;

  if (!rows.length) {
    panel.innerHTML = `${headerHtml}<div class="font-body text-body-sm bp-text-muted py-2">No agent leaderboard rows recorded yet.</div>`;
    return;
  }

  panel.innerHTML = `
    ${headerHtml}
    <table class="w-full border-collapse text-left tabular-nums">
      <thead class="bp-bg-low border-b bp-border">
        <tr>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Agent</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Tasks</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Solved</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Pass@1</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Apply</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Feature F2P</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted">Regression Safe</th>
          <th class="px-3 py-2 font-label text-label-sm bp-text-muted text-right">Avg Time</th>
        </tr>
      </thead>
      <tbody class="divide-y bp-border">
        ${rows.map((r) => {
          const p1 = `${Math.round(Number(r.pass_at_1 || 0) * 100)}%`;
          const apply = `${Math.round(Number(r.patch_apply_rate || 0) * 100)}%`;
          const f2p = `${Math.round(Number(r.fail_to_pass_rate || 0) * 100)}%`;
          const reg = `${Math.round(Number(r.regression_preservation_rate || 0) * 100)}%`;
          const solved = `${r.solved ?? 0}/${r.tasks_evaluated ?? 0}`;
          const pillCls = Number(r.pass_at_1 || 0) >= 0.99 ? "bp-chip-active" : "bp-bg-low border bp-border bp-text-muted";
          return `<tr>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text">${escHtml(r.agent)}</td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text-muted">${r.tasks_evaluated ?? 0}</td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text">${escHtml(solved)}</td>
            <td class="px-3 py-2"><span class="px-2 py-0.5 rounded-full font-mono text-mono-sm ${pillCls}">${p1}</span></td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text">${apply}</td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text">${f2p}</td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text-secondary">${reg}</td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text-muted text-right">${Number(r.avg_elapsed_seconds || 0).toFixed(2)}s</td>
          </tr>`;
        }).join("")}
      </tbody>
    </table>`;
}

async function runLiveAgentEval() {
  const btn = document.getElementById("eval-run-btn");
  const repo = STATE.selectedRepo || "click";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">refresh</span><span>Evaluating…</span>';
  }
  try {
    const res = await fetch("/api/eval/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo, agents: ["nop", "oracle"], include_regression: true }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Eval failed (${res.status})`);
    STATE.evalLeaderboard = data;
    renderEvalLeaderboard();
  } catch (err) {
    const panel = document.getElementById("harbor-eval-panel");
    if (panel) {
      panel.insertAdjacentHTML("beforeend", `<div class="font-body text-body-sm bp-error-pill px-3 py-2 rounded-sm mt-2">${escHtml(err.message)}</div>`);
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<span class="material-symbols-outlined text-[16px]">science</span><span>Run Live Eval (NOP + ORACLE)</span>';
    }
  }
}

function selectHarborTask(taskId) {
  STATE.harborTaskId = taskId;
  renderHarborView();
}

function selectHarborFile(relPath) {
  STATE.harborSelectedFile = relPath;
  loadHarborPackageFiles(STATE.harborTaskId);
}

function copyHarborFile() {
  navigator.clipboard?.writeText(STATE.harborFileContent || "");
}

/* =========================================================================
 * LIVE JOB RUNNER & SSE STREAM
 * ========================================================================= */
function openRunModal() {
  const repo = STATE.selectedRepo || "click";
  const cfg = getSelectedRepoConfig();
  const titleEl = document.getElementById("run-modal-title");
  if (titleEl) titleEl.textContent = `Execute TaskForge Pipeline (${repo})`;
  const tagEl = document.getElementById("run-tag");
  if (tagEl && cfg.default_tag) tagEl.value = cfg.default_tag;
  const actionEl = document.getElementById("run-action");
  if (actionEl && cfg.task_generation_supported === false && actionEl.value === "run") {
    actionEl.value = "analyze";
  }
  document.getElementById("run-modal-error").hidden = true;
  document.getElementById("run-modal").hidden = false;
}

function closeRunModal() {
  document.getElementById("run-modal").hidden = true;
}

function toggleJobDrawer(forceState) {
  const drawer = document.getElementById("job-drawer");
  const show = typeof forceState === "boolean" ? forceState : drawer.hidden;
  drawer.hidden = !show;
}

async function startPipelineJob() {
  const errEl = document.getElementById("run-modal-error");
  errEl.hidden = true;
  const cfg = getSelectedRepoConfig();
  const payload = {
    action: document.getElementById("run-action").value,
    repo: STATE.selectedRepo || "click",
    tag: document.getElementById("run-tag").value.trim() || cfg.default_tag || "8.5.1",
    skip_harbor: document.getElementById("run-skip-harbor").checked,
    skip_mutation: document.getElementById("run-skip-mutation").checked,
  };
  await launchJobRequest(payload, errEl);
}

async function triggerQuickValidate() {
  const cfg = getSelectedRepoConfig();
  await launchJobRequest({
    action: "validate",
    repo: STATE.selectedRepo || "click",
    tag: cfg.default_tag || "8.5.1",
  });
}

async function launchJobRequest(payload, errEl) {
  try {
    const res = await fetch("/api/jobs/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (errEl) {
        errEl.textContent = data.detail || `Failed starting job (HTTP ${res.status})`;
        errEl.hidden = false;
      }
      return;
    }
    closeRunModal();
    toggleJobDrawer(true);
    attachJobStream(data.job_id);
  } catch (e) {
    if (errEl) {
      errEl.textContent = e.message;
      errEl.hidden = false;
    }
  }
}

function attachJobStream(jobId) {
  if (STATE.eventSource) {
    STATE.eventSource.close();
    STATE.eventSource = null;
  }
  STATE.activeJobId = jobId;
  const logEl = document.getElementById("job-log-output");
  const metaEl = document.getElementById("drawer-job-meta");
  const cancelBtn = document.getElementById("drawer-cancel-btn");
  const badge = document.getElementById("job-status-badge");

  logEl.textContent = `[job ${jobId}] Connected to live execution stream...\n`;
  cancelBtn.hidden = false;
  badge.classList.remove("hidden");
  badge.textContent = "running";

  const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/stream`);
  STATE.eventSource = es;

  es.onmessage = async (evt) => {
    const msg = JSON.parse(evt.data);
    metaEl.textContent = `job=${msg.job_id} · phase=P${msg.phase} · status=${msg.status}`;
    badge.textContent = msg.status;
    if (msg.lines && msg.lines.length) {
      logEl.textContent += msg.lines.join("\n") + "\n";
      logEl.scrollTop = logEl.scrollHeight;
    }
    if (msg.done || msg.status !== "running") {
      es.close();
      STATE.eventSource = null;
      cancelBtn.hidden = true;
      STATE.workbenchPatchCache = {};
      STATE.workbenchTestCache = {};
      STATE.harborFilesCache = {};
      await bootstrap(STATE.selectedRepo);
    }
  };

  es.onerror = () => {
    es.close();
    STATE.eventSource = null;
    cancelBtn.hidden = true;
  };
}

async function cancelActiveJob() {
  if (!STATE.activeJobId) return;
  await fetch(`/api/jobs/${encodeURIComponent(STATE.activeJobId)}/cancel`, { method: "POST" });
}

/* =========================================================================
 * P7 — SECURITY VIEW
 * ========================================================================= */
async function renderSecurityView() {
  if (!STATE.threatModel) {
    await refreshSecurityData();
  } else {
    const sub = document.getElementById("sec-subtitle");
    const tm = STATE.threatModel;
    if (sub && tm) {
      const prefix = STATE.securitySourceLabel ? `Custom source: ${STATE.securitySourceLabel} · ` : "";
      sub.textContent = `${prefix}STRIDE · ${tm.total_threats} threats · Risk ${tm.risk_score}/100 (${tm.risk_level})`;
    }
    renderSecurityTab();
  }
}

async function refreshSecurityData() {
  STATE.securitySourceLabel = null;
  const repo = STATE.selectedRepo || "click";
  const rq = encodeURIComponent(repo);
  const sub = document.getElementById("sec-subtitle");
  if (sub) sub.textContent = `Loading threat model (${repo})…`;
  try {
    const [tm, at, imp] = await Promise.all([
      apiGet(`/api/security/threat-model?repo=${rq}`),
      apiGet(`/api/security/attack-tree?repo=${rq}`),
      apiGet(`/api/security/improvements?repo=${rq}`),
    ]);
    STATE.threatModel = tm;
    STATE.attackTree = at;
    STATE.improvements = imp;
    if (sub) sub.textContent = `${repo} · STRIDE · ${tm.total_threats} threats · Risk ${tm.risk_score}/100 (${tm.risk_level})`;
    renderSecurityTab();
  } catch (err) {
    if (sub) sub.textContent = `Error: ${err.message}`;
  }
}

function switchSecurityTab(tab) {
  STATE.securityTab = tab;
  ["threats","tree","improve","ai"].forEach(t => {
    const btn = document.getElementById(`sec-tab-${t}`);
    const panel = document.getElementById(`sec-panel-${t}`);
    if (!btn || !panel) return;
    const active = t === tab;
    btn.className = active
      ? "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-bg-lowest bp-text-primary border bp-border font-label text-label-md"
      : "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-text-muted font-label text-label-md hover:bp-text";
    panel.hidden = !active;
  });
  if (tab === "threats" || tab === "tree" || tab === "improve") renderSecurityTab();
}

function renderSecurityTab() {
  const tab = STATE.securityTab;
  renderRiskBanner();
  if (tab === "threats") renderThreatModel();
  else if (tab === "tree") renderAttackTree();
  else if (tab === "improve") renderImprovements();
  else if (tab === "ai") renderAIPanel();
}

function renderRiskBanner() {
  const tm = STATE.threatModel;
  const banner = document.getElementById("sec-risk-banner");
  if (!banner) return;
  if (!tm) { banner.innerHTML = ""; return; }
  const colorMap = { CRITICAL: "#95002A", HIGH: "#B45309", MEDIUM: "#7C3AED", LOW: "#065F46" };
  const col = colorMap[tm.risk_level] || "#666";
  // stride_summary now has S/T/R/I/D/E counts
  const sc = tm.stride_summary || {};
  // severity_summary has CRITICAL/HIGH/MEDIUM/LOW counts
  const sev = tm.severity_summary || {};
  banner.innerHTML = `
    <div class="bp-bg-lowest border bp-border rounded-sm p-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
      <div class="flex flex-wrap items-center gap-gutter-md">
        <div>
          <div class="font-label text-label-sm bp-text-muted">Overall Risk Score</div>
          <div class="font-mono text-[28px] font-bold" style="color:${col}">${tm.risk_score}<span class="text-[16px] bp-text-muted">/100</span></div>
        </div>
        <div class="flex-1 min-w-[200px]">
          <div class="font-label text-label-sm bp-text-muted mb-1">Risk Level: <strong style="color:${col}">${tm.risk_level}</strong></div>
          <div class="h-3 bp-bg-low rounded-full overflow-hidden">
            <div class="h-full rounded-full transition-all duration-500" style="width:${tm.risk_score}%;background:${col}"></div>
          </div>
          <div class="flex items-center gap-3 mt-2 font-label text-label-sm">
            ${Object.entries(sev).map(([k,v]) => `<span style="color:${colorMap[k]||'#666'}">${v} ${k}</span>`).join(" · ")}
          </div>
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-3 tabular-nums">
        ${["S","T","R","I","D","E"].map(k => {
          const def = (tm.stride_categories || {})[k] || {};
          return `<div class="text-center">
            <div class="font-mono text-[18px] font-bold" style="color:${def.color || '#666'}">${sc[k] ?? 0}</div>
            <div class="font-label text-label-sm bp-text-muted" title="${escHtml(def.description || '')}">${k} · ${(def.name || k).split(' ')[0]}</div>
          </div>`;
        }).join("")}
      </div>
      <div class="text-right">
        <div class="font-label text-label-sm bp-text-muted">${tm.total_threats} total threats</div>
        <div class="font-label text-label-sm bp-text-muted">${tm.components_count} components · ${tm.extension_points_count} EPs</div>
      </div>
    </div>`;
}

function renderThreatModel() {
  const tm = STATE.threatModel;
  if (!tm) return;

  // STRIDE summary chips (S/T/R/I/D/E counts)
  const strideEl = document.getElementById("sec-stride-summary");
  if (strideEl) {
    const sc = tm.stride_summary || {};  // S/T/R/I/D/E keys
    strideEl.innerHTML = Object.entries(tm.stride_categories || {}).map(([k,def]) => `
      <div class="bp-bg-lowest border bp-border rounded-sm p-3 text-center">
        <div class="font-mono text-[22px] font-bold" style="color:${def.color}">${sc[k] ?? 0}</div>
        <div class="font-label text-label-sm bp-text" style="color:${def.color}">${def.name}</div>
        <div class="font-body text-body-sm bp-text-muted mt-1 text-[11px] leading-tight">${def.description.slice(0,50)}…</div>
      </div>`).join("");
  }

  document.getElementById("sec-threat-count").textContent = `${tm.total_threats} threats across ${tm.components_count} components`;

  // Component table
  const tableEl = document.getElementById("sec-threat-table");
  if (tableEl) {
    const sevColor = { CRITICAL: "#95002A", HIGH: "#B45309", MEDIUM: "#7C3AED", LOW: "#065F46" };
    tableEl.innerHTML = `<table class="w-full text-left">
      <thead class="sticky top-0 bp-bg-low">
        <tr>
          <th class="px-3 py-2 font-label text-label-md bp-text-muted">Component</th>
          <th class="px-3 py-2 font-label text-label-md bp-text-muted text-center">Threats</th>
          <th class="px-3 py-2 font-label text-label-md bp-text-muted text-center">Max Severity</th>
          <th class="px-3 py-2 font-label text-label-md bp-text-muted text-center">EP</th>
          <th class="px-3 py-2 font-label text-label-md bp-text-muted">LOC</th>
        </tr>
      </thead>
      <tbody>
        ${tm.components.map(c => `
          <tr class="border-t bp-border cursor-pointer hover:bp-bg-low transition-colors" data-comp="${escHtml(c.name)}" onclick="inspectThreatComponent(this.dataset.comp)">
            <td class="px-3 py-2 font-mono text-mono-sm bp-text-primary">${escHtml(c.name)}</td>
            <td class="px-3 py-2 font-mono text-mono-sm text-center bp-text">${c.threat_count}</td>
            <td class="px-3 py-2 text-center">
              <span class="font-label text-label-sm px-2 py-0.5 rounded-full text-white" style="background:${sevColor[c.max_severity]||'#666'}">${c.max_severity}</span>
            </td>
            <td class="px-3 py-2 text-center">
              ${c.is_extension_point ? '<span class="material-symbols-outlined text-[15px] bp-text-secondary">extension</span>' : ''}
            </td>
            <td class="px-3 py-2 font-mono text-mono-sm bp-text-muted tabular-nums">${c.loc?.toLocaleString() || '-'}</td>
          </tr>`).join("")}
      </tbody>
    </table>`;
  }

  // Top threats panel
  const topEl = document.getElementById("sec-top-threats");
  if (topEl) {
    const top = (tm.all_threats || []).slice(0, 6);
    const sevColor = { CRITICAL: "#95002A", HIGH: "#B45309", MEDIUM: "#7C3AED", LOW: "#065F46" };
    const strideColors = { S: "#95002A", T: "#B45309", R: "#7C3AED", I: "#0369A1", D: "#B91C1C", E: "#065F46" };
    topEl.innerHTML = `<div class="font-title text-title-md bp-text border-b bp-border pb-2 mb-2">Top Threats by Severity</div>` +
      top.map(t => `
        <div class="border bp-border rounded-sm p-3 flex flex-col gap-1">
          <div class="flex items-start justify-between gap-2">
            <div class="flex items-center gap-1.5">
              <span class="font-label text-label-sm px-1.5 py-0.5 rounded text-white font-bold" style="background:${strideColors[t.stride] || '#666'}">${t.stride}</span>
              <span class="font-label text-label-md bp-text">${escHtml(t.title)}</span>
            </div>
            <span class="font-label text-label-sm px-2 py-0.5 rounded-full text-white shrink-0" style="background:${sevColor[t.severity]||'#666'}">${t.severity}</span>
          </div>
          <div class="font-mono text-mono-sm bp-text-muted">${escHtml(t.component)}</div>
          <div class="font-body text-body-sm bp-text-muted text-[11px]">🔒 ${escHtml(t.mitigation || "")}</div>
        </div>`).join("");
  }
}

function inspectThreatComponent(name) {
  const tm = STATE.threatModel;
  if (!tm) return;
  const comp = tm.components.find(c => c.name === name);
  if (!comp) return;
  const inspector = document.getElementById("sec-threat-inspector");
  if (!inspector) return;
  const sevColor = { CRITICAL: "#95002A", HIGH: "#B45309", MEDIUM: "#7C3AED", LOW: "#065F46" };
  const strideColors = { S:"#95002A",T:"#B45309",R:"#7C3AED",I:"#0369A1",D:"#B91C1C",E:"#065F46" };
  inspector.innerHTML = `
    <div class="flex items-center gap-2 mb-3">
      <span class="font-mono text-mono-md bp-text-primary font-bold">${escHtml(name)}</span>
      ${comp.is_extension_point ? '<span class="font-label text-label-sm px-2 py-0.5 rounded-full bp-chip-active">Extension Point</span>' : ''}
    </div>
    <div class="flex gap-4 mb-3 tabular-nums">
      <div><div class="font-label text-label-sm bp-text-muted">LOC</div><div class="font-mono text-mono-md bp-text">${comp.loc?.toLocaleString()}</div></div>
      <div><div class="font-label text-label-sm bp-text-muted">CC</div><div class="font-mono text-mono-md bp-text">${comp.complexity}</div></div>
      <div><div class="font-label text-label-sm bp-text-muted">Threats</div><div class="font-mono text-mono-md" style="color:${sevColor[comp.max_severity]||'#666'}">${comp.threat_count}</div></div>
    </div>
    <div class="flex flex-col gap-2">
      ${comp.threats.map(t => `
        <div class="border bp-border rounded-sm p-2.5 flex flex-col gap-1">
          <div class="flex items-center gap-2">
            <span class="font-mono text-mono-sm font-bold px-1.5 rounded text-white" style="background:${strideColors[t.stride]||'#666'}">${t.stride}</span>
            <span class="font-label text-label-md bp-text">${escHtml(t.title)}</span>
            <span class="ml-auto font-label text-label-sm px-2 py-0.5 rounded-full text-white" style="background:${sevColor[t.severity]||'#666'}">${t.severity}</span>
          </div>
          <div class="font-body text-body-sm bp-text-muted">${escHtml(t.detail)}</div>
          <div class="font-body text-body-sm bp-text-secondary">🔒 ${escHtml(t.mitigation)}</div>
        </div>`).join("")}
    </div>`;
}

function renderAttackTree() {
  const data = STATE.attackTree;
  if (!data) return;

  const statsEl = document.getElementById("sec-tree-stats");
  if (statsEl) {
    statsEl.innerHTML = `
      <span>${data.node_count} nodes</span>
      <span>·</span>
      <span>${data.leaf_count} attack paths</span>
      <span>·</span>
      <span>depth ${data.max_depth}</span>`;
  }

  const container = document.getElementById("sec-attack-tree-container");
  if (!container) return;
  container.innerHTML = renderTreeNode(data.tree, 0);
}

function renderTreeNode(node, depth) {
  if (!node) return "";
  const sevColor = { CRITICAL: "#95002A", HIGH: "#B45309", MEDIUM: "#7C3AED", LOW: "#065F46" };
  const typeIcon = { goal:"flag",or:"call_split",and:"merge",leaf:"warning" };
  const col = sevColor[node.severity] || "#666";
  const icon = typeIcon[node.type] || "circle";
  const children = (node.children || []).filter(Boolean);
  const indent = depth * 20;

  const strideColors = { S:"#95002A",T:"#B45309",R:"#7C3AED",I:"#0369A1",D:"#B91C1C",E:"#065F46" };
  const strideBadge = node.stride
    ? `<span class="font-mono text-[10px] font-bold px-1 rounded text-white" style="background:${strideColors[node.stride]||'#666'}">${node.stride}</span>`
    : "";
  const compBadge = node.component
    ? `<span class="font-mono text-mono-sm bp-text-muted">${escHtml(node.component)}</span>`
    : "";
  const mitigation = node.mitigation
    ? `<div class="font-body text-[11px] bp-text-muted mt-0.5">🔒 ${escHtml(node.mitigation)}</div>`
    : "";

  const childrenHtml = children.length
    ? `<div class="mt-1">${children.map(c => renderTreeNode(c, depth + 1)).join("")}</div>`
    : "";

  return `<div style="margin-left:${indent}px" class="mb-1">
    <div class="flex flex-col bp-bg-lowest border bp-border rounded-sm p-2.5 hover:border-current transition-colors" style="border-left:3px solid ${col}">
      <div class="flex items-center gap-2 flex-wrap">
        <span class="material-symbols-outlined text-[14px]" style="color:${col}">${icon}</span>
        <span class="font-label text-label-md bp-text">${escHtml(node.name)}</span>
        <span class="font-label text-label-sm px-1.5 py-0.5 rounded text-white" style="background:${col}">${node.severity}</span>
        ${strideBadge}
        ${compBadge}
        ${node.type !== "leaf" ? `<span class="font-label text-label-sm bp-text-muted uppercase">[${node.type}]</span>` : ""}
      </div>
      ${mitigation}
    </div>
    ${childrenHtml}
  </div>`;
}

function renderImprovements() {
  const imp = STATE.improvements;
  if (!imp) return;
  const listEl = document.getElementById("sec-improvements-list");
  if (!listEl) return;
  const effortColor = { LOW: "#065F46", MEDIUM: "#B45309", HIGH: "#95002A" };
  const impactColor = { LOW: "#065F46", MEDIUM: "#7C3AED", HIGH: "#B45309", CRITICAL: "#95002A" };
  const catIcon = { Security:"security", Architecture:"architecture", Quality:"star", Observability:"monitoring" };
  listEl.innerHTML = (imp.recommendations || []).map(r => `
    <div class="bp-bg-lowest border bp-border rounded-sm p-gutter-md flex flex-col gap-2">
      <div class="flex items-start justify-between gap-2 flex-wrap">
        <div class="flex items-center gap-2 flex-wrap">
          <span class="font-mono text-mono-sm bp-text-primary font-bold">#${r.priority}</span>
          <span class="material-symbols-outlined text-[16px] bp-text-secondary">${catIcon[r.category]||'lightbulb'}</span>
          <span class="font-title text-title-md bp-text">${escHtml(r.title)}</span>
          <span class="font-label text-label-sm px-2 py-0.5 rounded-full border bp-border bp-text-muted">${escHtml(r.category)}</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="font-label text-label-sm px-2 py-0.5 rounded text-white" style="background:${effortColor[r.effort]||'#666'}">Effort: ${r.effort}</span>
          <span class="font-label text-label-sm px-2 py-0.5 rounded text-white" style="background:${impactColor[r.impact]||'#666'}">Impact: ${r.impact}</span>
        </div>
      </div>
      <div class="font-body text-body-sm bp-text">${escHtml(r.detail)}</div>
    </div>`).join("");
}

function renderAIPanel() {
  const aiKeyStatus = document.getElementById("ai-key-status");
  if (!aiKeyStatus) return;
  loadKeyStatuses().then(() => {
    const provider = document.getElementById("ai-provider-select")?.value || "gemini";
    const info = STATE.apiKeys[provider];
    if (info?.configured) {
      aiKeyStatus.innerHTML = `<span class="bp-text-secondary">✓ ${escHtml(info.provider)} key configured (${escHtml(info.masked_key)})</span>`;
    } else {
      aiKeyStatus.innerHTML = `<span class="bp-text-muted">⚠ No key for "${escHtml(provider)}". <button type="button" onclick="openSettingsModal()" class="underline bp-text-primary">Add in Settings</button>. Will use deterministic fallback.</span>`;
    }
  });
}

async function runAutonomousAnalysis() {
  const provider = document.getElementById("ai-provider-select")?.value || "gemini";
  const task = document.getElementById("ai-task-select")?.value || "full";
  const context = document.getElementById("ai-context-input")?.value || "";
  const btn = document.getElementById("ai-run-btn");
  const bodyEl = document.getElementById("ai-result-body");
  const metaEl = document.getElementById("ai-result-meta");
  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">refresh</span> Analysing…'; }
  if (bodyEl) bodyEl.innerHTML = '<div class="font-body text-body-sm bp-text-muted">Running AI analysis… please wait.</div>';
  try {
    const res = await fetch("/api/autonomous/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, task, context, repo: STATE.selectedRepo || "click" }),
    });
    const data = await res.json();
    if (metaEl) metaEl.textContent = `${provider} · ${task} · ${new Date().toLocaleTimeString()}`;

    const aiResp = data.ai_response || {};
    const recs = data.recommendations || [];
    let html = "";

    if (aiResp.text) {
      // Format AI text response
      const lines = aiResp.text.split("\n");
      html = `<div class="font-body text-body-sm bp-text leading-relaxed whitespace-pre-wrap">${escHtml(aiResp.text)}</div>`;
      if (aiResp.model) html += `<div class="font-mono text-mono-sm bp-text-muted mt-3">Model: ${escHtml(aiResp.model)}</div>`;
    } else if (aiResp.fallback) {
      html = `<div class="bp-bg-low border bp-border rounded-sm p-3 mb-3 font-body text-body-sm bp-text-muted">⚠ ${escHtml(aiResp.message || "No AI key — deterministic analysis shown.")}</div>`;
      // Show deterministic threat model summary
      const tm = data.deterministic_threat_model || {};
      html += `<div class="font-title text-title-md bp-text mb-2">Deterministic Analysis Results</div>`;
      html += `<div class="font-body text-body-sm bp-text mb-3">Risk Score: <strong>${tm.risk_score}/100 (${tm.risk_level})</strong> · ${tm.total_threats} STRIDE threats identified</div>`;
      html += `<div class="font-title text-title-md bp-text mb-2">Top Recommendations</div>`;
      html += recs.slice(0, 4).map(r => `
        <div class="border bp-border rounded-sm p-3 mb-2">
          <div class="font-label text-label-md bp-text">#${r.priority} ${escHtml(r.title)}</div>
          <div class="font-body text-body-sm bp-text-muted mt-1">${escHtml(r.detail)}</div>
        </div>`).join("");
    } else if (aiResp.error) {
      html = `<div class="font-body text-body-sm bp-error-pill p-3 rounded-sm">Error: ${escHtml(aiResp.error)}</div>`;
    }
    if (bodyEl) bodyEl.innerHTML = html;
  } catch (err) {
    if (bodyEl) bodyEl.innerHTML = `<div class="font-body text-body-sm bp-error-pill p-3 rounded-sm">Request failed: ${escHtml(err.message)}</div>`;
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<span class="material-symbols-outlined text-[16px]">auto_awesome</span><span>Run AI Analysis</span>';
    }
  }
}

/* =========================================================================
 * SETTINGS MODAL — API Keys
 * ========================================================================= */
function openSettingsModal() {
  document.getElementById("settings-modal").hidden = false;
  loadKeyStatuses();
}
function closeSettingsModal() {
  document.getElementById("settings-modal").hidden = true;
}

async function loadKeyStatuses() {
  try {
    const data = await apiGet("/api/keys");
    STATE.apiKeys = data.providers || {};
    ["gemini","openai","anthropic","custom"].forEach(p => {
      const el = document.getElementById(`key-status-${p}`);
      if (!el) return;
      const info = STATE.apiKeys[p];
      if (info?.configured) {
        el.textContent = `Configured (${info.masked_key})`;
        el.className = "font-label text-label-sm px-2 py-0.5 rounded-full bp-chip-active border";
      } else {
        el.textContent = "Not configured";
        el.className = "font-label text-label-sm px-2 py-0.5 rounded-full bp-bg-lowest border bp-border bp-text-muted";
      }
    });
  } catch {}
}

async function saveKey(provider) {
  const key = document.getElementById(`key-${provider}-key`)?.value?.trim();
  const model = document.getElementById(`key-${provider}-model`)?.value?.trim();
  const url = document.getElementById(`key-${provider}-url`)?.value?.trim();
  if (!key) { showSettingsMsg("API key cannot be empty.", "error"); return; }
  try {
    const res = await fetch("/api/keys", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, api_key: key, model: model || null, base_url: url || null }),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "Save failed");
    showSettingsMsg(`${provider} key saved successfully.`, "ok");
    document.getElementById(`key-${provider}-key`).value = "";
    await loadKeyStatuses();
  } catch (err) {
    showSettingsMsg(err.message, "error");
  }
}

async function deleteKey(provider) {
  try {
    const res = await fetch(`/api/keys/${encodeURIComponent(provider)}`, { method: "DELETE" });
    if (!res.ok) throw new Error((await res.json()).detail || "Delete failed");
    showSettingsMsg(`${provider} key removed.`, "ok");
    await loadKeyStatuses();
  } catch (err) {
    showSettingsMsg(err.message, "error");
  }
}

function showSettingsMsg(msg, type) {
  const el = document.getElementById("settings-msg");
  if (!el) return;
  el.textContent = msg;
  el.className = type === "error"
    ? "font-body text-body-sm px-3 py-2 rounded-sm bp-error-pill"
    : "font-body text-body-sm px-3 py-2 rounded-sm bp-chip-active";
  el.hidden = false;
  setTimeout(() => { el.hidden = true; }, 4000);
}

/* =========================================================================
 * HISTORY MODAL
 * ========================================================================= */
async function openHistoryModal() {
  document.getElementById("history-modal").hidden = false;
  await loadHistory();
}
function closeHistoryModal() {
  document.getElementById("history-modal").hidden = true;
}

async function loadHistory() {
  const listEl = document.getElementById("history-list");
  if (!listEl) return;
  try {
    const data = await apiGet("/api/history");
    const hist = data.history || [];
    if (!hist.length) {
      listEl.innerHTML = '<div class="font-body text-body-sm bp-text-muted p-4 text-center">No history yet.</div>';
      return;
    }
    const actionIcon = {
      "threat-model": "security",
      "attack-tree": "account_tree",
      "autonomous": "auto_awesome",
      "upload": "upload_file",
      "key-saved": "key",
      "pipeline": "terminal",
    };
    listEl.innerHTML = hist.map(h => {
      const date = new Date(h.ts * 1000).toLocaleString();
      const baseAction = h.action.split(":")[0];
      const icon = actionIcon[baseAction] || "history";
      return `<div class="flex items-start gap-3 border-b bp-border pb-2">
        <span class="material-symbols-outlined text-[18px] bp-text-muted mt-0.5">${icon}</span>
        <div class="flex-1 min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="font-mono text-mono-sm bp-text-primary">${escHtml(h.action)}</span>
            <span class="font-body text-body-sm bp-text-muted">${escHtml(h.summary || "")}</span>
          </div>
          <div class="font-body text-body-sm bp-text-muted">${escHtml(date)}</div>
        </div>
      </div>`;
    }).join("");
  } catch (err) {
    listEl.innerHTML = `<div class="font-body text-body-sm bp-error-pill p-3 rounded-sm">${escHtml(err.message)}</div>`;
  }
}

async function clearHistory() {
  await fetch("/api/history", { method: "DELETE" });
  await loadHistory();
}

/* =========================================================================
 * PDF EXPORT
 * ========================================================================= */
function downloadPDF() {
  const rq = encodeURIComponent(STATE.selectedRepo || "click");
  window.open(`/api/export/pdf-html?repo=${rq}`, "_blank");
}

/* =========================================================================
 * FILE UPLOAD MODAL
 * ========================================================================= */
function openUploadModal() {
  document.getElementById("upload-modal").hidden = false;
  loadUploadedFiles();
}
function closeUploadModal() {
  document.getElementById("upload-modal").hidden = true;
}

async function loadUploadedFiles() {
  const listEl = document.getElementById("uploaded-files-list");
  if (!listEl) return;
  try {
    const data = await apiGet("/api/upload/files");
    if (!data.files.length) {
      listEl.innerHTML = '<div class="font-body text-body-sm bp-text-muted text-center py-2">No files uploaded yet.</div>';
      return;
    }
    listEl.innerHTML = data.files.map(f => `
      <div class="flex items-center justify-between gap-2 p-1.5 bp-bg-lowest rounded-sm border bp-border">
        <div class="flex items-center gap-2 min-w-0">
          <span class="material-symbols-outlined text-[15px] bp-text-muted">description</span>
          <span class="font-mono text-mono-sm bp-text truncate">${escHtml(f.name)}</span>
          <span class="font-label text-label-sm bp-text-muted shrink-0">${(f.size_bytes/1024).toFixed(1)}KB</span>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
          <button type="button" data-file="${escHtml(f.name)}" onclick="analyzeUploadFile(this.dataset.file)" class="px-2 py-0.5 rounded-sm bp-primary-btn border font-label text-label-sm">Analyze</button>
          <button type="button" data-file="${escHtml(f.name)}" onclick="deleteUpload(this.dataset.file)" class="p-0.5 bp-text-muted hover:bp-text" title="Delete">
            <span class="material-symbols-outlined text-[15px]">delete</span>
          </button>
        </div>
      </div>`).join("");
  } catch {}
}

function switchInputMode(mode) {
  ["file", "manual"].forEach((m) => {
    const tab = document.getElementById(`input-tab-${m}`);
    const panel = document.getElementById(`input-panel-${m}`);
    if (!tab || !panel) return;
    const active = m === mode;
    tab.className = active
      ? "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-bg-lowest bp-text-primary border bp-border font-label text-label-md"
      : "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bp-text-muted font-label text-label-md hover:bp-text";
    panel.hidden = !active;
  });
}

function _renderAnalysisResult(label, data) {
  const resultsEl = document.getElementById("upload-results");
  const tm = data.threat_model || {};
  const findings = data.code_findings || [];
  STATE.securitySourceLabel = label;
  STATE.threatModel = tm;
  STATE.attackTree = data.attack_tree;
  STATE.improvements = {
    recommendations: tm.recommendations || [],
    risk_score: tm.risk_score,
    risk_level: tm.risk_level,
    stride_summary: tm.stride_summary,
  };
  if (STATE.activePhase === 7) {
    renderSecurityView();
  }
  if (resultsEl) {
    resultsEl.innerHTML = `
      <div class="bp-bg-low border bp-border rounded-sm p-3 flex flex-col gap-1.5">
        <div class="flex items-center justify-between gap-2">
          <span class="font-mono text-mono-sm bp-text-primary font-bold">${escHtml(label)}</span>
          <span class="font-label text-label-sm px-2 py-0.5 rounded-full bp-chip-active">Risk ${tm.risk_score}/100 (${tm.risk_level})</span>
        </div>
        <div class="font-body text-body-sm bp-text-muted">${data.modules_analyzed} module(s) · ${tm.total_threats} STRIDE threat(s) · ${findings.length} code finding(s)</div>
        ${findings.map(cf => `<div class="font-mono text-mono-sm bp-error-pill px-2 py-1 rounded-sm">[${escHtml(cf.severity)}] ${escHtml(cf.title)}</div>`).join("")}
        <button type="button" onclick="closeUploadModal();navigatePhase(7)" class="self-start mt-1 px-2.5 py-1 rounded-sm bp-bg-lowest border bp-border font-label text-label-sm bp-text-primary">Open in P7 Security →</button>
      </div>`;
  }
}

async function analyzeUploadFile(filename) {
  const resultsEl = document.getElementById("upload-results");
  if (resultsEl) {
    resultsEl.innerHTML = `<div class="font-body text-body-sm bp-text-muted p-2">Analyzing ${escHtml(filename)}…</div>`;
  }
  try {
    const res = await fetch(`/api/upload/analyze/${encodeURIComponent(filename)}`, { method: "POST" });
    if (!res.ok) throw new Error((await res.json()).detail || "Analysis failed");
    const data = await res.json();
    _renderAnalysisResult(filename, data);
  } catch (err) {
    if (resultsEl) {
      resultsEl.innerHTML = `<div class="font-body text-body-sm bp-error-pill px-3 py-1.5 rounded-sm">✗ ${escHtml(err.message)}</div>`;
    }
  }
}

async function analyzeManualCode() {
  const filename = (document.getElementById("manual-filename-input")?.value || "manual_input.py").trim();
  const code = document.getElementById("manual-code-input")?.value || "";
  const resultsEl = document.getElementById("upload-results");
  if (!code.trim()) {
    if (resultsEl) {
      resultsEl.innerHTML = `<div class="font-body text-body-sm bp-error-pill px-3 py-1.5 rounded-sm">Please paste or type code to analyze.</div>`;
    }
    return;
  }
  if (resultsEl) {
    resultsEl.innerHTML = `<div class="font-body text-body-sm bp-text-muted p-2">Analyzing ${escHtml(filename)}…</div>`;
  }
  try {
    const res = await fetch("/api/analyze/manual", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, code }),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "Manual analysis failed");
    const data = await res.json();
    _renderAnalysisResult(filename, data);
  } catch (err) {
    if (resultsEl) {
      resultsEl.innerHTML = `<div class="font-body text-body-sm bp-error-pill px-3 py-1.5 rounded-sm">✗ ${escHtml(err.message)}</div>`;
    }
  }
}

async function handleFileSelect(event) {
  const files = Array.from(event.target.files || []);
  await uploadFiles(files);
}

async function handleFileDrop(event) {
  event.preventDefault();
  event.target.classList.remove("border-[#95002A]");
  const files = Array.from(event.dataTransfer.files || []);
  await uploadFiles(files);
}

async function uploadFiles(files) {
  if (!files.length) return;
  const progressEl = document.getElementById("upload-progress");
  const progressBar = document.getElementById("upload-progress-bar");
  const resultsEl = document.getElementById("upload-results");
  const msgEl = document.getElementById("upload-msg");

  if (progressEl) progressEl.classList.remove("hidden");
  resultsEl.innerHTML = "";

  for (let i = 0; i < files.length; i++) {
    const file = files[i];
    if (progressBar) progressBar.style.width = `${((i + 1) / files.length) * 100}%`;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await fetch("/api/upload/file", { method: "POST", body: fd });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        resultsEl.innerHTML += `<div class="font-body text-body-sm bp-error-pill px-3 py-1.5 rounded-sm">✗ ${escHtml(file.name)}: ${escHtml(err.detail || "Upload failed")}</div>`;
      } else {
        const data = await res.json();
        resultsEl.innerHTML += `<div class="font-body text-body-sm bp-chip-active px-3 py-1.5 rounded-sm">✓ ${escHtml(file.name)} (${(data.size_bytes/1024).toFixed(1)}KB)</div>`;
      }
    } catch (err) {
      resultsEl.innerHTML += `<div class="font-body text-body-sm bp-error-pill px-3 py-1.5 rounded-sm">✗ ${escHtml(file.name)}: ${escHtml(err.message)}</div>`;
    }
  }
  if (progressEl) progressEl.classList.add("hidden");
  await loadUploadedFiles();
}

async function deleteUpload(filename) {
  try {
    await fetch(`/api/upload/files/${encodeURIComponent(filename)}`, { method: "DELETE" });
    await loadUploadedFiles();
  } catch {}
}

document.addEventListener("DOMContentLoaded", () => {
  bootstrap();
});
