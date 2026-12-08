/** Round domain/ticks to readable steps that always include 0. */
export function niceAxis(minVal: number, maxVal: number): {
  domain: [number, number];
  ticks: number[];
} {
  const lo = Math.min(minVal, 0);
  const hi = Math.max(maxVal, 0);
  const span = Math.max(hi - lo, 1);
  const rough = span / 4;
  const pow = 10 ** Math.floor(Math.log10(rough));
  const residual = rough / pow;
  let step = pow;
  if (residual > 5) step = 10 * pow;
  else if (residual > 2) step = 5 * pow;
  else if (residual > 1) step = 2 * pow;

  // Pad by one step so bars aren't flush with the frame
  let niceMin = Math.floor(lo / step) * step - step;
  let niceMax = Math.ceil(hi / step) * step + step;
  if (niceMin > 0) niceMin = 0;
  if (niceMax < 0) niceMax = 0;

  const ticks: number[] = [];
  for (let v = niceMin; v <= niceMax + step * 1e-9; v += step) {
    ticks.push(Number(v.toFixed(10)));
  }
  if (!ticks.some((t) => Math.abs(t) < 1e-12)) {
    ticks.push(0);
    ticks.sort((a, b) => a - b);
  }
  return { domain: [niceMin, niceMax], ticks };
}
