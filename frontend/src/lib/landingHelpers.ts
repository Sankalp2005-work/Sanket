export interface MiniMapFeature {
  name: string;
  d: string;
  fill: string;
  count: number;
}

export function fetchBriefingAndEvalFallbackSafe(
  costLabel: string,
  accuracyLabel: string
): string {
  return `${costLabel} • ${accuracyLabel}`;
}
