options(
  "model",
  Object.fromEntries(
    ["RF3", "R3", "EP", "EQ3", "R1", "R7", "RF7", "GB7", "LM7"].map((k) => [k, label[k]]),
  ),
);
bind(["model", "period", "shock"], () => {
  const d = data[$("period").value],
    score = $("model").value;
  const rows = d.costs.filter((r) => r.score === score && r.assumption === $("shock").value);
  const paths = [0, 5, 10, 20, 50].map((f) =>
    ["standard", "buffer"].map((p) => rows.find((r) => +r.bps === f && r.policy === p)),
  );
  table(
    "fees",
    ["单边费用", "普通净年化", "缓冲净年化", "普通换手", "缓冲换手", "缓冲回撤"],
    paths.map(([a, b]) => [
      a.bps + " bp",
      pct(a.cagr),
      pct(b.cagr),
      pct(a.turnover),
      pct(b.turnover),
      pct(b.drawdown),
    ]),
  );
  const [a, b] = paths[2],
    diff = (b.mean_ret - a.mean_ret) * 10000;
  $("diff").textContent =
    "单边 10 bp 时，缓冲相对普通持仓的月均净收益差为 " +
    (diff > 0 ? "+" : "") +
    diff.toFixed(2) +
    " bp。月均双边换手从 " +
    pct(a.turnover) +
    " 变为 " +
    pct(b.turnover) +
    "。";
  table(
    "audit",
    ["规则", "目标席位", "收益缺失", "入场无行情", "退出无行情"],
    d.execution_audit
      .filter((r) => r.score === score)
      .map((r) => [
        r.policy === "buffer" ? "缓冲" : "普通",
        fmt(r.seats),
        r.missing_labels,
        r.no_entry_print,
        r.no_exit_print,
      ]),
  );
});
