function render() {
  const d = data[$("period").value],
    k = $("pair").value;
  const r = d.paired.find((x) => x.pair === k),
    isIC = k === "P1" || k === "P2";
  const num = (v) => (isIC ? (+v).toFixed(5) : (10000 * v).toFixed(2) + " bp");
  const rows = d.differences,
    peak = Math.max(...rows.map((t) => Math.abs(t[k])));
  $("summary").innerHTML = [
    ["月均差", num(r.mean)],
    ["领先月份", r.wins + " / 36"],
    ["去掉最佳月", num(r.without_best)],
  ]
    .map(([a, b]) => "<div><small>" + a + "</small><strong>" + b + "</strong></div>")
    .join("");
  $("heat").innerHTML =
    "<span>月</span>" + Array.from({ length: 12 }, (_, i) => "<span>" + (i + 1) + "</span>").join("");
  for (const t of rows) {
    if (t.ym.endsWith("01"))
      $("heat").insertAdjacentHTML("beforeend", "<span>" + t.ym.slice(0, 4) + "</span>");
    const b = document.createElement("button"),
      v = +t[k];
    b.style.backgroundColor =
      v === 0
        ? "#eee"
        : "rgba(" +
          (v > 0 ? "0,141,108" : "227,97,39") +
          "," +
          (0.12 + (0.46 * Math.abs(v)) / peak) +
          ")";
    b.textContent = isIC ? v.toFixed(3) : Math.round(v * 10000);
    b.title = t.ym + "  " + num(v);
    b.setAttribute("aria-label", b.title);
    b.onclick = () => {
      $("heat")
        .querySelectorAll("button")
        .forEach((x) => x.setAttribute("aria-pressed", String(b === x)));
      $("inspect").textContent =
        t.ym.slice(0, 4) +
        " 年 " +
        Number(t.ym.slice(4)) +
        " 月　" +
        {
          P1: "三因子 Ridge − 单 EP Ridge",
          P2: "随机森林 − Ridge",
          P3_sim: "普通森林 − 普通 Ridge",
          P4_sim: "缓冲森林 − 普通森林",
        }[k] +
        (isIC ? "，Rank IC 差为 " : "，模拟净收益差为 ") +
        num(v) +
        "。";
    };
    $("heat").append(b);
  }
  $("heat").querySelector("button").click();

  const w = $("weight").value;
  const order = ["EP", "R3", "RF3", "R7", "RF7", "GB7", "EQ3", "POOL"];
  const r2Map = Object.fromEntries(d.r2_oos.map((x) => [x.score, +x.r2_oos]));
  const rows2 = order
    .map((s) => d.weighting_summary.find((x) => x.weight === w && x.bps === "10" && x.score === s))
    .filter(Boolean);
  table(
    "modelsTable",
    ["模型", "月均 IC", "样本外 R²", "净年化", "信息比率", "双边换手", "最大回撤"],
    rows2.map((x) => [
      label[x.score] || x.score,
      x.ic ? fixed(x.ic) : "—",
      Object.hasOwn(r2Map, x.score) ? (r2Map[x.score] * 100).toFixed(3) + "%" : "—",
      pct(x.cagr),
      x.ir ? Number(x.ir).toFixed(2) : "—",
      pct(x.turnover),
      pct(x.drawdown),
    ]),
  );

  const feat = $("mechFeat").value;
  const mRows = d.mechanism_1d.filter((x) => x.feature === feat);
  table(
    "mechTable",
    ["五分组", "实际月均收益", "R3 平均预测", "RF3 平均预测", "R3 选股占比", "RF3 选股占比"],
    mRows.map((x) => [
      "Q" + x.quintile,
      pct(x.realized_ret),
      pct(x.r3_score),
      pct(x.rf3_score),
      pct(x.r3_top20_share),
      pct(x.rf3_top20_share),
    ]),
  );
}
bind(["period", "pair", "weight", "mechFeat"], render);
