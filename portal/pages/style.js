const plot = createPlot();
options("constraint", modes);
options(
  "model",
  Object.fromEntries(["GB7", "RF7", "R7"].map((k) => [k, label[k]])),
);
function render() {
  const per = $("period").value;
  const d = data[per].style_summary;
  const rows = Object.entries(modes).map(([m, t]) => [
    t,
    ...[$("model").value, "EP"].map((k) => d.find((x) => x.score === k && x.mode === m)),
  ]);
  const rule = $("constraint").value;
  const series = data[per].styles;
  const paths = [$("model").value, "EP"].map((k) => {
    const nav = series.filter((x) => x.score === k && x.mode === rule).map((x) => +x.nav);
    return { nav: [1, ...nav], net: +d.find((x) => x.score === k && x.mode === rule).net };
  });
  plot(
    paths,
    [
      label[$("model").value],
      "单 EP",
      modes[rule] + "，同一股票池内比较两种打分方法。每月等权持有，买卖各扣 0.1%。",
    ],
    +series[0].ym.slice(0, 4),
  );
  bars(
    "bars",
    rows.flatMap(([t, a, b]) => [
      [t + " · 模型", +a.net],
      [t + " · EP", +b.net],
    ]),
  );
  table(
    "details",
    ["规则", "模型 IC", "单 EP IC", "模型换手", "模型回撤", "年化差（百分点）"],
    rows.map(([t, a, b]) => [
      t,
      fixed(a.ic),
      fixed(b.ic),
      pct(a.turnover),
      pct(a.drawdown),
      ((a.net - b.net) * 100).toFixed(2),
    ]),
  );

  const p2 = data[per].p2_style_summary;
  table(
    "p2Style",
    ["风格规则", "单 EP IC / 净年化", "R3 IC / 净年化", "RF3 IC / 净年化", "RF3 − R3 IC 差"],
    Object.entries(modes).map(([m, t]) => {
      const ep = p2.find((x) => x.mode === m && x.score === "EP");
      const r3 = p2.find((x) => x.mode === m && x.score === "R3");
      const rf3 = p2.find((x) => x.mode === m && x.score === "RF3");
      return [
        t,
        fixed(ep.ic) + " / " + pct(ep.net),
        fixed(r3.ic) + " / " + pct(r3.net),
        fixed(rf3.ic) + " / " + pct(rf3.net),
        ((+rf3.ic - +r3.ic) >= 0 ? "+" : "") + (+rf3.ic - +r3.ic).toFixed(4),
      ];
    }),
  );

  const aw = $("alphaWeight").value;
  const order = ["EP", "R3", "RF3", "R7", "RF7", "GB7"];
  const ar = data[per].alpha_regression.filter(
    (x) => x.weight === aw && x.bps === "10" && x.factor_set === "VW" && x.spec === "three_factor",
  );
  const sw = data[per].size_weights.filter((x) => x.weight === aw);
  table(
    "alphaTable",
    ["模型", "年化三因子 Alpha", "Alpha t 值", "小盘载荷 β_SMB (t)", "价值载荷 β_VMG", "R²", "小盘 Q1 权重"],
    order.map((s) => {
      const r = ar.find((x) => x.score === s);
      const q = sw.find((x) => x.score === s);
      return [
        label[s] || s,
        (+r.alpha_ann >= 0 ? "+" : "") + pct(r.alpha_ann),
        Number(r.alpha_t).toFixed(2),
        Number(r.beta_smb).toFixed(2) + " (" + Number(r.t_smb).toFixed(2) + ")",
        Number(r.beta_vmg).toFixed(2),
        Number(r.r2).toFixed(3),
        pct(q.mv_q1),
      ];
    }),
  );
}
bind(["period", "model", "constraint", "alphaWeight"], render);
