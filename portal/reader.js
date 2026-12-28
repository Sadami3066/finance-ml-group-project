const $ = (id) => document.getElementById(id);
const pct = (v) => (100 * v).toFixed(2) + "%",
  fixed = (v) => Number(v).toFixed(4);
const fmt = (n) => Number(n).toLocaleString("en-US");
const label = {
  EP: "单 EP",
  POOL: "全池基准",
  EQ3: "三因子等权 (EQ3)",
  R1: "单因子 Ridge (R1)",
  R3: "三因子 Ridge (R3)",
  R7: "七因子 Ridge (R7)",
  RF3: "三因子随机森林 (RF3)",
  RF7: "七因子随机森林 (RF7)",
  GB7: "七因子 LightGBM (GB7)",
  LM7: "七因子 LambdaMART（归档）",
};
const modes = {
  raw: "全池排名",
  within: "市值分组",
  exclude_small: "剔除最小组",
  neutral: "得分中性化",
};
function options(id, dict) {
  $(id).replaceChildren(...Object.entries(dict).map(([key, text]) => new Option(text, key)));
}
function table(id, head, rows) {
  $(id).innerHTML =
    "<table><thead><tr>" +
    head.map((t) => "<th>" + t + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows.map((row) => "<tr>" + row.map((t) => "<td>" + t + "</td>").join("") + "</tr>").join("") +
    "</tbody></table>";
}
function bars(id, list) {
  const max = Math.max(...list.map((x) => x[1]));
  $(id).innerHTML = list
    .map(
      ([k, v]) =>
        '<div class="rail"><span>' +
        k +
        '</span><div><i style="width:' +
        (100 * v) / max +
        '%"></i></div><output>' +
        pct(v) +
        "</output></div>",
    )
    .join("");
}
function bind(ids, render) {
  ids.forEach((id) => ($(id).onchange = render));
  render();
}
document.querySelectorAll(".scroll").forEach((e) => (e.tabIndex = 0));
