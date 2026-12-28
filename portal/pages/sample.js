function show() {
  const d = data[$("period").value],
    r = d.sample.find((v) => v.ym === $("month").value);
  $("counts").innerHTML = [
    ["共同池股票数", r.pool],
    ["有收益标签", r.known],
    ["扩展池股票数", r.extra],
  ]
    .map(([k, n]) => "<div><small>" + k + "</small><strong>" + fmt(n) + "</strong></div>")
    .join("");
  $("loss").textContent =
    "当月有 " +
    (r.pool - r.known) +
    " 只股票缺少后续收益，仍保留选股资格。四项新增信息不完整的股票有 " +
    (r.pool - r.extra) +
    " 只。扩展池中有 " +
    fmt(r.extra_known) +
    " 只可评价排名。";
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
