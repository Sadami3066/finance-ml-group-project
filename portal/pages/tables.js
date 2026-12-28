const names = {
  year: "年份",
  ym: "信号月",
  rows: "训练行数",
  asof: "拟合日期",
  last_exit: "最近退出",
  scored: "打分数",
  mode: "规则",
  policy: "持仓规则",
  score: "模型",
  ic: "排名相关",
  turnover: "双边换手",
  net: "净年化",
  drawdown: "最大回撤",
  ret: "月净收益",
  nav: "净值",
  bps: "单边费率",
  assumption: "缺失情景",
  cash: "现金",
  retention: "留存比例",
  missing: "缺失数",
  months: "月数",
  cagr: "复合年化",
  vol: "年化波动",
  mean_ret: "月均收益",
  wins: "胜月",
  tied: "平月",
  mean: "平均差",
  left: "左侧",
  right: "右侧",
  metric: "指标",
  without_best: "去最佳月",
  low: "下界",
  high: "上界",
  known: "有收益",
  fund: "财务完整",
  liquid: "流动性完整",
  revision: "版本待核",
  extra_revision: "新增版本待核",
  pool: "共同池",
  extra: "扩展池",
  extra_known: "扩展池有收益",
  seats: "目标席位",
  missing_labels: "收益缺失",
  no_entry_print: "入场无行情",
  no_exit_print: "退出无行情",
  pair: "比较",
  reason: "原因",
  n: "有效月份",
  holm: "校正 p",
  se: "标准误",
  block_low: "重抽下界",
  block_high: "重抽上界",
  P1: "信息增量",
  P2: "模型增量",
  P3_sim: "收益差",
  P4_sim: "缓冲差",
  weight: "权重方式",
  ret_vol_ratio: "收益波动比",
  active_mean: "月均主动收益",
  tracking_error: "跟踪误差",
  ir: "信息比率",
  factor_set: "因子加权",
  spec: "回归设定",
  alpha: "月度 Alpha",
  alpha_ann: "年化 Alpha",
  alpha_se: "Alpha 标准误",
  alpha_t: "Alpha t 值",
  alpha_p_norm: "正态 p 值",
  alpha_p_t: "t 分布 p 值",
  beta_mkt: "市场载荷",
  beta_smb: "小盘载荷",
  se_smb: "SMB 标准误",
  t_smb: "SMB t 值",
  beta_vmg: "价值载荷",
  se_vmg: "VMG 标准误",
  t_vmg: "VMG t 值",
  r2: "拟合优度 R²",
  y1: "第一年均差",
  y2: "第二年均差",
  y3: "第三年均差",
  mv_q1: "市值 Q1 占比",
  mv_q2: "市值 Q2 占比",
  mv_q3: "市值 Q3 占比",
  mv_q4: "市值 Q4 占比",
  mv_q5: "市值 Q5 占比",
  feature: "输入因子",
  quintile: "五分组",
  realized_ret: "实际月均收益",
  r3_score: "R3 平均预测",
  rf3_score: "RF3 平均预测",
  r3_top20_share: "R3 选股占比",
  rf3_top20_share: "RF3 选股占比",
  mse_model: "模型月均 MSE",
  mse_histmean: "历史均值 MSE",
  r2_oos: "样本外 R²",
  r2_y1: "第一年 R²",
  r2_y2: "第二年 R²",
  r2_y3: "第三年 R²",
  q1: "Q1 收益",
  q2: "Q2 收益",
  q3: "Q3 收益",
  q4: "Q4 收益",
  q5: "Q5 收益",
  q5_minus_q1: "Q5 减 Q1",
  q5_minus_pool: "Q5 减全池",
  q5_gt_q1_months: "Q5 胜 Q1 月数",
  monotonicity_rho: "单调性秩相关",
  horizon: "远期月数",
  months_all: "全部月数",
  ic_all: "全部月均 IC",
  months_common: "共同起点月数",
  ic_common: "共同起点 IC",
  ew_net_ret: "等权月净收益",
  vw_net_ret: "市值加权月净收益",
  mv_q1_share: "小盘 Q1 权重",
};
let rows, cols, list, page, sortBy, dir;
const limit = 12;
function drawRows() {
  const total = Math.max(1, Math.ceil(list.length / limit));
  $("status").textContent =
    $("dataset").value +
    ".csv　·　共 " +
    rows.length +
    " 行，匹配 " +
    list.length +
    " 行　·　共 " +
    total +
    " 页";
  $("prev").disabled = page === 1;
  $("next").disabled = page === total;
  options("page", Object.fromEntries(Array.from({ length: total }, (_, i) => [i + 1, i + 1])));
  $("page").value = page;
  $("download").disabled = !list.length;
  const t = document.createElement("table"),
    head = t.createTHead().insertRow(),
    body = t.createTBody();
  cols.forEach((c) => {
    const th = document.createElement("th"),
      b = document.createElement("button");
    b.textContent = (names[c] || c) + (sortBy === c ? (dir === 1 ? " ↑" : " ↓") : "");
    b.onclick = () => {
      dir = sortBy === c ? -dir : 1;
      sortBy = c;
      apply();
    };
    th.append(b);
    if (names[c]) {
      const s = document.createElement("small");
      s.textContent = c;
      th.append(s);
    }
    head.append(th);
  });
  list.slice((page - 1) * limit, page * limit).forEach((r) => {
    const tr = body.insertRow();
    for (const c of cols) {
      const cell = tr.insertCell(),
        v = r[c];
      cell.textContent = !v ? "—" : v.length > 11 && Number.isFinite(+v) ? Number(v).toPrecision(7) : v;
      cell.title = v;
    }
  });
  $("grid").replaceChildren(t);
  $("grid").scrollTop = 0;
}
function apply() {
  const q = $("query").value.trim().toLowerCase(),
    field = $("field").value;
  list = rows.filter((r) =>
    (field === "*" ? Object.values(r) : [r[field]]).some((v) => v.toLowerCase().includes(q)),
  );
  if (sortBy)
    list.sort((a, b) => {
      const u = a[sortBy],
        v = b[sortBy];
      return dir * (Number.isFinite(+u) && Number.isFinite(+v) ? +u - v : u.localeCompare(v));
    });
  page = 1;
  drawRows();
}
function reset() {
  $("query").value = "";
  sortBy = null;
  dir = 1;
  $("field").value = "*";
  apply();
  $("grid").scrollLeft = 0;
}
function openTable() {
  const [p, key] = location.hash.slice(1).split("/");
  const period = ["holdout", "development"].includes(p) ? p : "holdout",
    db = data[period];
  const k = Object.hasOwn(db, key) ? key : "core_summary";
  $("period").value = period;
  options("dataset", Object.fromEntries(Object.keys(db).map((n) => [n, data.titles[n]])));
  $("dataset").value = k;
  rows = db[k];
  cols = Object.keys(rows[0]);
  options("field", { "*": "全部字段", ...Object.fromEntries(cols.map((c) => [c, names[c] || c])) });
  reset();
}
$("period").onchange = $("dataset").onchange = () => {
  const p = $("period").value,
    k = $("dataset").value;
  location.hash = p + "/" + (data[p][k] ? k : "paired");
};
window.onhashchange = openTable;
$("prev").onclick = () => {
  page--;
  drawRows();
};
$("next").onclick = () => {
  page++;
  drawRows();
};
$("page").onchange = () => {
  page = +$("page").value;
  drawRows();
};
$("field").onchange = $("query").oninput = apply;
$("clear").onclick = reset;
$("download").onclick = () => {
  const text = [cols.join(","), ...list.map((r) => cols.map((c) => r[c]).join(","))].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  a.download = $("period").value + "-" + $("dataset").value + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
openTable();
