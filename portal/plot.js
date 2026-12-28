function createPlot() {
  let a,
    b,
    left,
    right,
    note,
    startYear,
    cursor = null,
    point;
  const graph = $("graph");
  function draw() {
    if (!a) return;
    const ic = a.nav.length === 36,
      last = a.nav.length - 1;
    const format = ic ? (v) => v.toFixed(4) : pct;
    $("axis").textContent = ic ? "月度 Rank IC" : "模拟净值　起始值 1.00";
    $("measure").textContent = ic ? "月均 Rank IC" : "扣费后模拟年化收益";
    $("first").textContent = left;
    $("second").textContent = right;
    $("gb").textContent = format(a.net);
    $("ep").textContent = format(b.net);
    const d = a.net - b.net;
    $("gapTitle").textContent = ic ? "平均差" : "年化差";
    $("delta").textContent =
      (d >= 0 ? "+" : "−") +
      (ic ? Math.abs(d).toFixed(5) : (Math.abs(d) * 100).toFixed(2) + " 个百分点");
    $("explain").textContent = note;
    const w = $("graph").clientWidth,
      h = $("graph").clientHeight;
    const lines = [a.nav, b.nav],
      colors = ["#007660", "#d95126"];
    const x = (i) => 40 + ((w - 60) * i) / last;
    const scale = ic ? 10 : 5,
      min = Math.floor(Math.min(...lines.flat()) * scale),
      max = Math.ceil(Math.max(...lines.flat()) * scale);
    const y = (n) => 14 + ((h - 48) * (max - n * scale)) / (max - min);
    const path = (arr) => arr.map((n, i) => (i ? "L" : "M") + x(i) + " " + y(n)).join(" ");
    let svg =
      '<defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="#007660" stop-opacity=".14"/><stop offset="1" stop-color="#007660" stop-opacity=".01"/></linearGradient></defs>';
    const label = (u, v, t, anchor = "end") =>
      '<text x="' +
      u +
      '" y="' +
      v +
      '" fill="#5f6f69" font-size="12" text-anchor="' +
      anchor +
      '">' +
      t +
      "</text>";
    for (let tick = min; tick <= max; tick++) {
      const v = y(tick / scale);
      svg +=
        '<path d="M40 ' +
        v +
        " H" +
        x(last) +
        '" stroke="' +
        (tick === (ic ? 0 : 5) ? "#9fafa7" : "#d9dfd7") +
        '" stroke-dasharray="' +
        (tick === (ic ? 0 : 5) ? "4 3" : "0") +
        '"/>' +
        label(31, v + 4, (tick / scale).toFixed(1));
    }
    for (let i = 0; i <= 36; i += w < 540 ? 12 : 6) {
      svg += label(
        x(i - (ic && i ? 1 : 0)),
        h - 7,
        i === 0
          ? ic
            ? String(startYear).slice(-2) + ".01"
            : "起点"
          : startYear - 1 + Math.ceil(i / 12) + (w < 540 ? "" : i % 12 ? ".06" : ".12"),
        "middle",
      );
    }
    if (!ic) svg += '<path fill="url(#wash)" d="' + path(a.nav) + " V" + y(min / scale) + ' H40 Z"/>';
    lines.forEach((arr, i) => {
      svg +=
        '<path d="' +
        path(arr) +
        '" fill="none" stroke="' +
        colors[i] +
        '" stroke-linejoin="round" stroke-width="2.6"/><circle cx="' +
        x(last) +
        '" cy="' +
        y(arr[last]) +
        '" r="4.2" fill="' +
        colors[i] +
        '"/>';
    });
    $("svg").innerHTML = svg + '<g id="marker"></g>';
    point = (i) => {
      if (i !== null) i = Math.min(last, i);
      cursor = i;
      $("tip").hidden = i === null;
      if (i === null) {
        $("marker").innerHTML = "";
        return;
      }
      $("marker").innerHTML =
        '<path stroke="#82978e" stroke-dasharray="4 3" d="M' +
        x(i) +
        " 9V" +
        (h - 30) +
        '"/>' +
        lines
          .map(
            (arr, j) =>
              '<circle cx="' +
              x(i) +
              '" cy="' +
              y(arr[i]) +
              '" r="5" fill="' +
              colors[j] +
              '" stroke="white" stroke-width="2"/>',
          )
          .join("");
      const j = ic ? i + 1 : i;
      const month = j
        ? startYear - 1 + Math.ceil(j / 12) + " 年 " + (((j - 1) % 12) + 1) + " 月信号"
        : "起点";
      $("tip").textContent =
        month +
        "\n" +
        left +
        "   " +
        a.nav[i].toFixed(ic ? 4 : 3) +
        "\n" +
        right +
        "   " +
        b.nav[i].toFixed(ic ? 4 : 3);
      $("tip").style.left =
        Math.max(
          0,
          Math.min(w - $("tip").offsetWidth, x(i) + (i < 19 ? 12 : -$("tip").offsetWidth - 12)),
        ) + "px";
    };
    point(null);
  }
  graph.onpointermove = graph.onpointerdown = (e) =>
    point(
      Math.min(
        36,
        Math.max(
          0,
          Math.round(
            ((e.clientX - graph.getBoundingClientRect().left - 40) * (a.nav.length - 1)) /
              (graph.clientWidth - 60),
          ),
        ),
      ),
    );
  graph.onpointerleave = graph.onblur = () => point(null);
  graph.onkeydown = (e) => {
    if (e.key === "Escape") point(null);
    if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
      e.preventDefault();
      const step = e.key === "ArrowRight" ? 1 : -1;
      point(Math.max(0, (cursor ?? (step > 0 ? (a.nav.length === 36 ? -1 : 0) : a.nav.length)) + step));
    }
  };
  new ResizeObserver(draw).observe(graph);
  return (paths, labels, year) => {
    [a, b] = paths;
    [left, right, note] = labels;
    startYear = year;
    draw();
  };
}
