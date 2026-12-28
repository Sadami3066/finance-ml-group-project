options("fn", Object.fromEntries(data.map((r, i) => [r.name, i + 1 + " · " + r.title])));
let pos = 0;
function show() {
  pos = Math.max(
    0,
    data.findIndex((r) => r.name === location.hash.slice(1)),
  );
  const r = data[pos];
  $("fn").value = r.name;
  $("title").textContent = r.title;
  $("desc").textContent = r.note;
  $("copy").textContent = "复制函数";
  $("sourceLink").textContent = r.path + " · " + r.name + "() ↗";
  $("sourceLink").href = r.url;
  $("num").textContent = pos + 1 + " / " + data.length;
  $("prev").disabled = pos === 0;
  $("next").disabled = pos === data.length - 1;
  const box = $("source");
  box.replaceChildren();
  box.style.setProperty("--start", r.start - 1);
  for (const line of r.source.split("\n")) {
    const row = document.createElement("div");
    const pattern =
      /(#.*|"[^"]*"|'[^']*'|\b(?:if|elif|else|def|for|return|in|class|import|as|from|not|and|or|raise|True|False|None|with|while|continue|break)\b)/g;
    line.split(pattern).forEach((t, i) => {
      if (i % 2 === 0) row.append(document.createTextNode(t));
      else {
        const span = document.createElement("span");
        span.className = t.startsWith("#") ? "comment" : /^["']/.test(t) ? "str" : "word";
        span.textContent = t;
        row.append(span);
      }
    });
    box.append(row);
  }
  box.scrollTop = box.scrollLeft = 0;
}
$("fn").onchange = () => (location.hash = $("fn").value);
$("prev").onclick = () => (location.hash = data[pos - 1].name);
$("next").onclick = () => (location.hash = data[pos + 1].name);
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(data[pos].source);
    $("copy").textContent = "已复制";
  } catch {
    getSelection().selectAllChildren($("source"));
    $("copy").textContent = "已选中，请复制";
  }
};
window.onhashchange = show;
show();
