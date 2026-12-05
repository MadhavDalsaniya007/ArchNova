export const FT_PER_M = 3.28084;

export function toDisplayLen(ft, unit = "ft") {
  return unit === "m" ? +(ft / FT_PER_M).toFixed(2) : +Number(ft).toFixed(1);
}

export function fromDisplayLen(val, unit = "ft") {
  return unit === "m" ? +(val * FT_PER_M).toFixed(2) : +Number(val).toFixed(2);
}

export function formatDim(ft, unit = "ft") {
  return `${toDisplayLen(ft, unit)}${unit === "m" ? "m" : "'"}`;
}

export function formatArea(sqft, unit = "ft") {
  if (unit === "m") return `${(sqft / (FT_PER_M * FT_PER_M)).toFixed(1)} m²`;
  return `${Math.round(sqft)} sq ft`;
}

export function formatMoney(amount, symbol = "₹") {
  const num = Number(amount || 0);
  if (symbol === "₹") {
    if (num >= 1e7) return `₹${(num / 1e7).toFixed(2)} Cr`;
    if (num >= 1e5) return `₹${(num / 1e5).toFixed(2)} L`;
    return `₹${Math.round(num).toLocaleString("en-IN")}`;
  }
  return `${symbol}${Math.round(num).toLocaleString("en-US")}`;
}
