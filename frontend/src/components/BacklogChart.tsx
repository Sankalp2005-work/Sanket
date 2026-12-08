"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DepartmentBacklogItem } from "@/lib/api";
import { EmptyState } from "./EmptyState";

export interface BacklogChartProps {
  items: DepartmentBacklogItem[];
}

export function BacklogChart({ items }: BacklogChartProps) {
  if (items.length === 0) {
    return (
      <EmptyState
        title="No backlog data"
        description="Department backlog counts will appear once grievances exist."
      />
    );
  }

  const chartData = items.map((item) => ({
    name: item.department_code,
    fullName: item.department_name,
    "Auto-Routed": item.auto_routed_count,
    "Human Review": item.abstained_count,
    Overridden: item.overridden_count,
    Pending: item.pending_count,
    Reopened: item.reopened_count ?? 0,
    "Awaiting Citizen": item.resolved_count ?? 0,
  }));

  return (
    <div style={{ width: "100%", height: 280 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={chartData}
          margin={{ top: 8, right: 12, left: -12, bottom: 8 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="var(--border-subtle)"
          />
          <XAxis
            dataKey="name"
            interval={0}
            tickFormatter={(val: string) =>
              val.length > 12 ? `${val.slice(0, 11)}…` : val
            }
            tick={{ fill: "var(--text-muted)", fontSize: 10 }}
            angle={-35}
            textAnchor="end"
            height={70}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fill: "var(--text-muted)", fontSize: 11 }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "var(--bg-surface)",
              border: "1px solid var(--border-strong)",
              borderRadius: "var(--radius-sm)",
              color: "var(--text-primary)",
              fontSize: "0.8125rem",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "0.75rem" }} />
          <Bar
            dataKey="Auto-Routed"
            stackId="a"
            fill="var(--status-auto-routed)"
          />
          <Bar
            dataKey="Human Review"
            stackId="a"
            fill="var(--status-abstained)"
          />
          <Bar
            dataKey="Overridden"
            stackId="a"
            fill="var(--status-overridden)"
          />
          <Bar dataKey="Pending" stackId="a" fill="var(--urgency-3)" />
          <Bar dataKey="Reopened" stackId="a" fill="var(--status-reopened)" />
          <Bar dataKey="Awaiting Citizen" stackId="a" fill="var(--status-resolved)" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
