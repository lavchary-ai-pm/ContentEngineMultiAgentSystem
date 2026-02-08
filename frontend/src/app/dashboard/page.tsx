"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import type { PipelineStats } from "@/lib/types";

export default function DashboardPage() {
  const [stats, setStats] = useState<PipelineStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<PipelineStats>("/dashboard/stats")
      .then(setStats)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Trends</h1>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <Card key={i}>
              <CardContent className="pt-6">
                <div className="h-16 animate-pulse rounded bg-muted" />
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Trends</h1>
        <p className="text-muted-foreground">
          No data yet. Run a pipeline batch to see analytics.
        </p>
      </div>
    );
  }

  const metrics = [
    {
      label: "Input-to-Draft Rate",
      value: `${stats.input_to_draft_rate}%`,
      sub: `${stats.total_drafts} drafts from ${stats.total_sources} sources`,
    },
    {
      label: "User Approved Rate",
      value: `${stats.input_to_approved_rate}%`,
      sub: "Drafts approved by user",
    },
    {
      label: "First-Pass Approval",
      value: `${stats.first_pass_approval_rate}%`,
      sub: "Approved without any manual edits",
    },
    {
      label: "Manual Edit Rate",
      value: `${stats.user_edit_rate}%`,
      sub: "Drafts you manually revised",
    },
    {
      label: "Avg Edits/Draft",
      value: `${stats.avg_edits_per_draft}`,
      sub: "Your manual edits per draft",
    },
    {
      label: "Judge Caveat Rate",
      value: `${stats.rejection_after_max_revisions_rate}%`,
      sub: "% of Judge approvals with caveats",
    },
    {
      label: "Avg Pipeline Time",
      value: stats.avg_time_to_approval_seconds
        ? `${stats.avg_time_to_approval_seconds.toFixed(1)}s`
        : "N/A",
      sub: "Source to approval-ready draft",
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Trends</h1>
        <p className="text-muted-foreground">
          Pipeline performance metrics.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
        {metrics.map((m) => (
          <Card key={m.label}>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-muted-foreground">
                {m.label}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{m.value}</div>
              <p className="text-xs text-muted-foreground">{m.sub}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
