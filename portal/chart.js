const $ = (id) => document.getElementById(id);
const pct = (n) => (n * 100).toFixed(2) + "%";
const spct = (n) => (n >= 0 ? "+" : "−") + (Math.abs(n) * 100).toFixed(2) + "%";
const comparisons = {
  P1: [
    "三因子 Ridge",
    "单 EP Ridge",
    "固定岭回归，增加 ROE 和动量。三因子的平均排名只略有改善，36 个月中有 15 个月领先。",
  ],
  P2: [
    "随机森林",
    "岭回归",
    "保持三个输入不变。随机森林在 25 个月排名更准，三个年度的平均排名优势都为正。",
  ],
  P3: [
    "随机森林",
    "岭回归",
    "相同的三因子和持仓规则下，随机森林排得更准，但扣费后的收益差仍有较大不确定性。",
  ],
  P4: ["森林 · 缓冲", "森林 · 普通", "固定三因子森林分数。放宽旧仓保留线后，换手减少，净收益略降。"],
};
function table(key) {
  const names = [
    "单 EP",
    "三因子 Ridge (R3)",
    "三因子森林 (RF3)",
    "七因子 Ridge (R7)",
    "七因子森林 (RF7)",
    "七因子 GB (GB7)",
  ];
  $("factors").innerHTML = study.weighting[key]
    .map(
      ([cagr, ir, alpha, dd], i) =>
        "<tr><td>" +
        names[i] +
        "</td><td>" +
        pct(cagr) +
        "</td><td>" +
        ir.toFixed(2).replace("-", "−") +
        "</td><td>" +
        spct(alpha) +
        "</td><td>" +
        pct(dd).replace("-", "−") +
        "</td></tr>",
    )
    .join("");
  $("factorText").textContent =
    key === "VW"
      ? "改为市值加权后，七因子 LightGBM 年化从 22.69% 跌至 7.39%（跑输全池 10.91%），三因子随机森林则以 17.78%、信息比率 1.17 稳居前列。"
      : "等权下七因子森林与 LightGBM 年化高达 24.82% 与 22.69%，但扣除市场、小盘与价值三因子后，年化 Alpha 仅 +1.69% 与 +0.26%（t 值均不显著）。";
}
function select(id, update) {
  const buttons = $(id).querySelectorAll("button");
  buttons.forEach(
    (b) =>
      (b.onclick = () => {
        buttons.forEach((t) => t.setAttribute("aria-pressed", String(b === t)));
        update(b.dataset.id);
      }),
  );
}
const plot = createPlot();
const compare = (key) => plot(study.paths[key], comparisons[key], 2023);
select("modes", compare);
select("models", table);
table("VW");
compare("P3");
