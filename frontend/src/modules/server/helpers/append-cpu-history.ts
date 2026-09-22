import type { ServerOverview } from '../queries/get-server-overview/get-server-overview.model';

export const CPU_HISTORY_LIMIT = 30;

export interface CpuHistorySample {
  sampledAt: string;
  percent: number;
}

export interface CpuHistorySummary {
  values: number[];
  average: number;
  peak: number;
}

export function appendCpuHistory(
  history: readonly CpuHistorySample[],
  overview: ServerOverview,
): CpuHistorySample[] {
  if (history.at(-1)?.sampledAt === overview.sampled_at) return [...history];

  return [
    ...history,
    { sampledAt: overview.sampled_at, percent: overview.cpu.percent },
  ].slice(-CPU_HISTORY_LIMIT);
}

export function summarizeCpuHistory(
  history: readonly CpuHistorySample[],
  fallbackPercent: number,
): CpuHistorySummary {
  const values = history.map((sample) => sample.percent);
  if (!values.length) {
    return { values, average: fallbackPercent, peak: fallbackPercent };
  }
  return {
    values,
    average: values.reduce((sum, value) => sum + value, 0) / values.length,
    peak: Math.max(...values),
  };
}
