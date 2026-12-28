const $ = (id) => document.getElementById(id);
const pct = (v) => (100 * v).toFixed(2) + "%",
  fixed = (v) => Number(v).toFixed(4);
const fmt = (n) => Number(n).toLocaleString("en-US");
const label = {
  EP: "单 EP",
  POOL: "全池等权",
  EQ3: "三因子等权",
  R1: "单因子 Ridge",
  R3: "三因子 Ridge",
  R7: "七因子 Ridge",
  RF3: "三因子随机森林",
  RF7: "七因子随机森林",
  GB7: "七因子 LightGBM",
  LM7: "七因子 LambdaMART",
  GB9L: "GB ＋流动性",
  GB9F: "GB ＋基本面",
  GB11: "十一因子 LightGBM",
  R9L: "Ridge ＋流动性",
  R9F: "Ridge ＋基本面",
  R11: "十一因子 Ridge",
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
