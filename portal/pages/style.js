const plot = createPlot();
options("constraint", modes);
function render() {
  const d =
    data[$("period").value][$("pool").value === "main" ? "style_summary" : "extra_style_summary"];
  const rows = Object.entries(modes).map(([m, t]) => [
    t,
    ...[$("model").value, "EP"].map((k) => d.find((x) => x.score === k && x.mode === m)),
  ]);
  const rule = $("constraint").value;
  const series = data[$("period").value][$("pool").value === "main" ? "styles" : "extra_styles"];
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
}
function pool() {
  const keys =
    $("pool").value === "main"
      ? ["GB7", "RF7", "R7", "LM7"]
      : ["GB11", "GB7", "GB9F", "GB9L", "R11", "R7", "R9F", "R9L"];
  options("model", Object.fromEntries(keys.map((k) => [k, label[k]])));
  render();
}
$("pool").onchange = pool;
$("constraint").onchange = $("model").onchange = $("period").onchange = render;
pool();
