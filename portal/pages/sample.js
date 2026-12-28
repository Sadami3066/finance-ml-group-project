function show() {
  const d = data[$("period").value],
    r = d.sample.find((v) => v.ym === $("month").value);
  const miss = Number(r.pool) - Number(r.known);
  $("counts").innerHTML = [
    ["共同池股票数", r.pool],
    ["有收益标签", r.known],
    ["缺失标签数", miss],
  ]
    .map(([k, n]) => "<div><small>" + k + "</small><strong>" + fmt(n) + "</strong></div>")
    .join("");
  $("loss").textContent =
    "当月有 " +
    miss +
    " 只股票缺少后续收益，仍保留打分与选股资格，避免使用未来信息提前删股。全部三因子与七因子模型均在同一共同池上比较。";
  table(
    "folds",
    ["年份", "训练行数", "最后退出日", "拟合日", "打分行数"],
    d.core_folds.map((x) => [x.year, fmt(x.rows), x.last_exit, x.asof, fmt(x.scored)]),
  );
}
function period() {
  options(
    "month",
    Object.fromEntries(
      data[$("period").value].sample.map((r) => [r.ym, r.ym.slice(0, 4) + " / " + r.ym.slice(4)]),
    ),
  );
  show();
}
$("period").onchange = period;
$("month").onchange = show;
period();
