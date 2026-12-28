table(
  "contrast",
  ["主比较", "开发期均差", "留出期均差", "留出期胜月"],
  data.holdout.paired.map((r, i) => {
    const format = (x) => (i < 2 ? (+x).toFixed(5) : (+x * 10000).toFixed(2) + " bp");
    return [
      r.pair.slice(0, 2),
      format(data.development.paired[i].mean),
      format(r.mean),
      r.wins + " / 36",
    ];
  }),
);
