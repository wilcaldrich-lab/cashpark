/* Cash Score is this site's own grading rule. It is not a regulator's score. */
(function (root) {
  function num(v) {
    var n = Number(v);
    return Number.isFinite(n) && n >= 0 ? n : null;
  }
  function dollars(n) {
    var neg = n < 0;
    var abs = Math.abs(n);
    var parts = abs.toFixed(2).split('.');
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (neg ? '-$' : '$') + parts[0] + '.' + parts[1];
  }
  function pct(n) {
    return (Math.round(n * 100) / 100).toFixed(2) + '%';
  }
  function letter(score) {
    if (score >= 97) return 'A+';
    if (score >= 93) return 'A';
    if (score >= 90) return 'A-';
    if (score >= 87) return 'B+';
    if (score >= 83) return 'B';
    if (score >= 80) return 'B-';
    if (score >= 77) return 'C+';
    if (score >= 73) return 'C';
    if (score >= 70) return 'C-';
    if (score >= 60) return 'D';
    return 'F';
  }
  function compoundGap(total, weightedPct, benchPct, years) {
    var w = weightedPct / 100;
    var b = benchPct / 100;
    var ahead = total * Math.pow(1 + b, years);
    var yours = total * Math.pow(1 + w, years);
    return Math.round((ahead - yours) * 100) / 100;
  }
  function grade(input) {
    var buckets = input.buckets || [];
    var total = 0;
    var weightedSum = 0;
    buckets.forEach(function (b) {
      var amt = num(b.amount);
      var apy = num(b.apy);
      if (amt == null || apy == null) return;
      total += amt;
      weightedSum += amt * apy;
    });
    if (total <= 0) return null;
    var weighted = weightedSum / total;
    var bench = num(input.benchmark);
    var cpi = num(input.cpi);
    if (bench == null || bench <= 0 || cpi == null) return null;
    var yieldPts = 50 * Math.min(1, weighted / bench);
    var spread = bench - cpi;
    var realPts = 0;
    if (weighted >= cpi) {
      realPts = spread > 0 ? 25 * Math.min(1, (weighted - cpi) / spread) : 25;
    }
    var expenses = num(input.expenses);
    var physical = num(input.physical);
    var liquid = num(input.liquid);
    var emergencyPts = null;
    var months = null;
    if (expenses != null && expenses > 0 && liquid != null && physical != null) {
      months = liquid / expenses;
      var cover = months >= 6 ? 15 : months >= 3 ? 10 : months >= 1 ? 5 : 0;
      var buffer = physical >= 200 && physical <= 1000 ? 10 : physical > 1000 ? 5 : 0;
      emergencyPts = cover + buffer;
    }
    var raw = yieldPts + realPts;
    var denom = 75;
    if (emergencyPts != null) {
      raw += emergencyPts;
      denom = 100;
    }
    var score = Math.round((raw / denom) * 1000) / 10;
    if (score > 100) score = 100;
    if (score < 0) score = 0;
    return {
      total: total,
      weighted: weighted,
      real: weighted - cpi,
      score: score,
      letter: letter(score),
      months: months,
      gap1: compoundGap(total, weighted, bench, 1),
      gap5: compoundGap(total, weighted, bench, 5),
      emergencyScored: emergencyPts != null
    };
  }
  root.cashScoreGrade = grade;
  root.cashScoreDollars = dollars;
  root.cashScorePct = pct;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { grade: grade, dollars: dollars, pct: pct, letter: letter };
  }
})(typeof window !== 'undefined' ? window : globalThis);
