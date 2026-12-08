"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { count, percent } from "@/lib/format";
import type { HistogramBin } from "@/lib/types";
import { Card, Empty } from "../ui";

const label = (b: HistogramBin) => `${percent(b.low)}–${percent(b.high)}`;

export function Histogram({ bins }: { bins: HistogramBin[] }) {
  const total = bins.reduce((sum, b) => sum + b.count, 0);
  if (total === 0) return <Empty>No pairs were scored.</Empty>;
  const data = bins.map((b) => ({ range: label(b), count: b.count }));
  return (
    <Card className="p-4">
      <div role="img" aria-label={`Histogram of final similarity scores for ${count(total)} checked pairs. Data table below.`} className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-rule)" />
            <XAxis dataKey="range" tick={{ fontSize: 11, fontFamily: "var(--font-mono)", fill: "var(--color-muted)" }} tickLine={false} axisLine={{ stroke: "var(--color-rule)" }} interval="preserveStartEnd" />
            <YAxis allowDecimals={false} width={44} tick={{ fontSize: 11, fontFamily: "var(--font-mono)", fill: "var(--color-muted)" }} tickLine={false} axisLine={false} />
            <Tooltip
              cursor={{ fill: "var(--color-wash)" }}
              formatter={(value) => [count(Number(value)), "Pairs"]}
              contentStyle={{ border: "1px solid var(--color-rule)", borderRadius: 6, fontSize: 12, fontFamily: "var(--font-mono)" }}
            />
            <Bar dataKey="count" fill="var(--color-amber)" radius={[2, 2, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-center text-xs text-muted">Final similarity score of every compared pair</p>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-muted">View as table</summary>
        <table className="num mt-2 w-full max-w-sm text-xs">
          <thead className="text-left text-muted">
            <tr>
              <th scope="col" className="py-1 font-medium">Score range</th>
              <th scope="col" className="py-1 text-right font-medium">Pairs</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((b) => (
              <tr key={b.low} className="border-t border-rule">
                <td className="py-1">{label(b)}</td>
                <td className="py-1 text-right">{count(b.count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </Card>
  );
}
