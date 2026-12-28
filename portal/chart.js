const $ = (id) => document.getElementById(id);
const pct = (n) => (n * 100).toFixed(2) + "%";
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
  const names = ["七因子", "＋基本面", "＋流动性", "十一因子"];
  $("factors").innerHTML = study.factors[key]
    .map(
      ([ic, n, d], i) =>
        "<tr><td>" +
        names[i] +
        "</td><td>" +
        ic.toFixed(4) +
        "</td><td>" +
        pct(n) +
        "</td><td>" +
        pct(d).replace("-", "−") +
        "</td></tr>",
    )
    .join("");
  $("factorText").textContent =
    key === "GB"
      ? "给七因子加入流动性信息，月均 Rank IC 从 0.0825 升到 0.0987。再加基本面，只升到 0.0995。"
      : "十一因子 Ridge 的排名比 LightGBM 略准，净年化却低约 5.16 个百分点。";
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
table("GB");
compare("P3");
