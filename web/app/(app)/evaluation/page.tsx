"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, Empty, ErrorState, Loading, PageHeader, SectionTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { count, dateTime, percent } from "@/lib/format";
import type { EvalRun, MethodMetrics } from "@/lib/types";
import { useQuery } from "@/lib/use-query";

// Five series need to stay tellable apart without relying on hue alone: the legend
// names them, tooltips print values, and every chart has a "view as table" twin.
const SERIES_COLOURS = ["#1B1F24", "#6B7280", "#B8B2A7", "#FFE066", "#D97706"];
const AXIS = { fontSize: 11, fontFamily: "var(--font-mono)", fill: "var(--color-muted)" };
const TOOLTIP = { border: "1px solid var(--color-rule)", borderRadius: 6, fontSize: 12, fontFamily: "var(--font-mono)" };

const label = (name: string) =>
  ({ winnow: "Tokens", ast: "Structure", embed: "Semantic" })[name] ??
  (name.startsWith("fitted") ? "Fusion (fitted)" : name.startsWith("configured") ? "Fusion (previous)" : name);

export default function EvaluationPage() {
  const run = useQuery("eval", api.eval.latest);

  if (run.error?.status === 404) {
    return (
      <>
        <PageHeader title="Evaluation" />
        <Empty>
          No benchmark has been run yet. Generate one with <code className="num">python -m eval.run_benchmark</code> from <code className="num">backend/</code>.
        </Empty>
      </>
    );
  }
  if (run.error) return <ErrorState error={run.error} onRetry={run.reload} />;
  if (!run.data) return <Loading label="Loading benchmark…" />;
  return <Report run={run.data} />;
}

function Report({ run }: { run: EvalRun }) {
  const { metrics, dataset, fusion } = run;
  const levels = Object.keys(dataset.levels);
  const methods = metrics.methods;

  const overall = [
    { metric: "Average precision", ...Object.fromEntries(methods.map((m) => [m.name, m.average_precision])) },
    { metric: "Precision", ...Object.fromEntries(methods.map((m) => [m.name, m.precision])) },
    { metric: "Recall", ...Object.fromEntries(methods.map((m) => [m.name, m.recall])) },
  ];
  const byLevel = levels.map((level) => ({
    level,
    ...Object.fromEntries(methods.map((m) => [m.name, m.by_level[level]?.recall ?? 0])),
  }));
  const share = metrics.candidates.pairs_possible ? metrics.candidates.pairs_checked / metrics.candidates.pairs_possible : null;

  return (
    <>
      <PageHeader eyebrow={`Benchmark run ${dateTime(run.created_at)}`} title="Evaluation" />
      <p className="-mt-3 mb-6 max-w-3xl text-sm text-muted">
        How well each detector, and the fused score, finds planted copies. Variants are made by an automatic obfuscator at six
        levels (L1 whitespace → L6 partial rewrite) and mixed with unrelated solutions as negatives. Source: {dataset.source}.
      </p>

      <div className="mb-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Submissions">{count(dataset.submissions)}</Stat>
        <Stat label="Copied pairs">{count(dataset.positive_pairs)}</Stat>
        <Stat label="Unrelated pairs">{count(dataset.negative_pairs)}</Stat>
        <Stat label="Runtime" note="per 100 submissions">{metrics.seconds_per_100_submissions.toFixed(1)} s</Stat>
      </div>

      <div className="space-y-10">
        <section aria-labelledby="overall">
          <SectionTitle><span id="overall">Overall, cross-validated</span></SectionTitle>
          <ChartCard
            description="Average precision, precision and recall of each method over the whole benchmark"
            data={overall}
            xKey="metric"
            methods={methods}
            rowLabel="Metric"
          />
        </section>

        <section aria-labelledby="levels">
          <SectionTitle><span id="levels">Recall by obfuscation level</span></SectionTitle>
          <ChartCard
            description="Share of copied pairs caught at each obfuscation level"
            data={byLevel}
            xKey="level"
            methods={methods}
            rowLabel="Level"
          />
          <p className="mt-2 text-xs text-muted">
            L1 whitespace/comments · L2 renamed identifiers · L3 reordering · L4 dead code · L5 loop/conditional swaps · L6 partial rewrite
            (cumulative).
          </p>
        </section>

        <div className="grid gap-6 lg:grid-cols-2">
          <section aria-labelledby="fusion">
            <SectionTitle><span id="fusion">Fitted fusion</span></SectionTitle>
            <Card className="p-5">
              <table className="num w-full text-sm">
                <tbody>
                  <Row k="Method" v={fusion.method} />
                  <Row k="Weight: tokens" v={fusion.weight_winnow.toFixed(2)} />
                  <Row k="Weight: structure" v={fusion.weight_ast.toFixed(2)} />
                  <Row k="Weight: semantic" v={fusion.weight_embed.toFixed(2)} />
                  <Row k="Bias" v={fusion.bias.toFixed(2)} />
                  <Row k="Flag threshold" v={fusion.threshold.toFixed(3)} />
                  <Row k="Target precision" v={percent(fusion.target_precision)} />
                </tbody>
              </table>
            </Card>
          </section>

          <section aria-labelledby="candidates">
            <SectionTitle><span id="candidates">Candidate generation</span></SectionTitle>
            <Card className="p-5 text-sm">
              <p>
                Compared <span className="num font-medium">{count(metrics.candidates.pairs_checked)}</span> of{" "}
                <span className="num font-medium">{count(metrics.candidates.pairs_possible)}</span> possible pairs
                {share !== null && <> (<span className="num">{percent(share)}</span>)</>}, yet kept every copied pair at each level:
              </p>
              <table className="num mt-3 w-full text-xs">
                <thead className="text-left text-muted">
                  <tr>
                    <th scope="col" className="py-1 font-medium">Level</th>
                    <th scope="col" className="py-1 text-right font-medium">Copies kept</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(metrics.candidates.recall_by_level).map(([level, recall]) => (
                    <tr key={level} className="border-t border-rule">
                      <td className="py-1">{level}</td>
                      <td className="py-1 text-right">{percent(recall)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </section>
        </div>

        <section aria-labelledby="samples">
          <SectionTitle><span id="samples">Hand-made check on the demo samples</span></SectionTitle>
          <div className="grid gap-4 sm:grid-cols-2">
            {Object.entries(metrics.samples).map(([lang, s]) => (
              <Card key={lang} className="p-5 text-sm">
                <h3 className="font-medium">{lang === "cpp" ? "C++" : lang === "python" ? "Python" : lang}</h3>
                <p className="mt-2">
                  Fitted fusion caught <span className="num font-medium">{s.fitted.caught} of {s.fitted.planted}</span> planted copies with{" "}
                  <span className="num font-medium">{s.fitted.false_positives.length}</span> false positives.
                </p>
                <p className="mt-1 text-muted">
                  Previous fusion: <span className="num">{s.previous.caught} of {s.previous.planted}</span> caught,{" "}
                  <span className="num">{s.previous.false_positives.length}</span> false positives.
                </p>
              </Card>
            ))}
          </div>
        </section>

        <details className="rounded-lg border border-rule bg-sheet px-4 py-3 text-sm">
          <summary className="cursor-pointer font-medium">Full written report</summary>
          <pre className="num mt-3 max-h-[32rem] overflow-auto whitespace-pre-wrap text-xs leading-5">{run.report}</pre>
        </details>
      </div>
    </>
  );
}

function ChartCard({
  description,
  data,
  xKey,
  methods,
  rowLabel,
}: {
  description: string;
  data: Record<string, string | number>[];
  xKey: string;
  methods: MethodMetrics[];
  rowLabel: string;
}) {
  return (
    <Card className="p-4">
      <div role="img" aria-label={`${description}. Data table below.`} className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-rule)" />
            <XAxis dataKey={xKey} tick={AXIS} tickLine={false} axisLine={{ stroke: "var(--color-rule)" }} />
            <YAxis domain={[0, 1]} tickFormatter={(v: number) => percent(v)} width={44} tick={AXIS} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ fill: "var(--color-wash)" }} formatter={(v, name) => [percent(Number(v)), label(String(name))]} contentStyle={TOOLTIP} />
            <Legend formatter={(name: string) => <span style={{ color: "var(--color-ink)" }}>{label(name)}</span>} wrapperStyle={{ fontSize: 12 }} />
            {methods.map((m, i) => (
              <Bar key={m.name} dataKey={m.name} fill={SERIES_COLOURS[i % SERIES_COLOURS.length]} stroke="var(--color-ink)" strokeWidth={0.5} radius={[2, 2, 0, 0]} isAnimationActive={false} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-muted">View as table</summary>
        <div className="overflow-x-auto">
          <table className="num mt-2 w-full text-xs">
            <thead className="text-left text-muted">
              <tr>
                <th scope="col" className="py-1 pr-4 font-medium">{rowLabel}</th>
                {methods.map((m) => (
                  <th key={m.name} scope="col" className="py-1 pr-4 text-right font-medium">{label(m.name)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.map((row) => (
                <tr key={String(row[xKey])} className="border-t border-rule">
                  <th scope="row" className="py-1 pr-4 text-left font-normal">{row[xKey]}</th>
                  {methods.map((m) => (
                    <td key={m.name} className="py-1 pr-4 text-right">{percent(Number(row[m.name]))}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </Card>
  );
}

function Stat({ label, note, children }: { label: string; note?: string; children: React.ReactNode }) {
  return (
    <Card className="p-4">
      <p className="text-xs font-medium uppercase tracking-wider text-muted">{label}</p>
      <p className="num mt-1 text-3xl font-semibold tracking-tight">{children}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </Card>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <tr className="border-b border-rule last:border-0">
      <th scope="row" className="py-1.5 text-left font-sans font-normal text-muted">{k}</th>
      <td className="py-1.5 text-right">{v}</td>
    </tr>
  );
}
