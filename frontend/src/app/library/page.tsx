"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { apiFetch } from "@/lib/api";
import type { Draft, Evaluation } from "@/lib/types";

// --- Helpers ---

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString("en-US", {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function dateKey(dateStr: string): string {
  const d = new Date(dateStr);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function groupByDate(drafts: Draft[]): Map<string, Draft[]> {
  const groups = new Map<string, Draft[]>();
  for (const draft of drafts) {
    const key = dateKey(draft.created_at);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(draft);
  }
  return groups;
}

function scoreColor(score: number): string {
  if (score >= 8) return "text-green-600";
  if (score >= 6) return "text-yellow-600";
  return "text-red-500";
}

function barWidth(score: number): string {
  return `${(score / 10) * 100}%`;
}

function barColor(score: number): string {
  if (score >= 8) return "bg-green-500";
  if (score >= 6) return "bg-yellow-500";
  return "bg-red-500";
}

function statusBadgeVariant(status: string): "default" | "secondary" | "destructive" | "outline" {
  if (status === "posted") return "default";
  if (status === "rejected") return "destructive";
  return "outline";
}

function statusLabel(status: string): string {
  if (status === "posted") return "Approved";
  if (status === "rejected") return "Rejected";
  return "Draft";
}

const SCORE_LABELS: Record<string, string> = {
  helpfulness: "Helpfulness",
  harmlessness: "Harmlessness",
  honesty: "Honesty",
  hook_strength: "Hook Strength",
  voice_match: "Voice Match",
  engagement_potential: "Engagement",
  clarity: "Clarity",
};

const SCORE_KEYS = Object.keys(SCORE_LABELS);

// --- Components ---

function ScoreBreakdown({ evaluation }: { evaluation: Evaluation }) {
  const [showReasoning, setShowReasoning] = useState(false);
  const reasoning: Record<string, string> = evaluation.score_reasoning_json
    ? JSON.parse(evaluation.score_reasoning_json)
    : {};

  return (
    <div className="space-y-2">
      {SCORE_KEYS.map((key) => {
        const score = evaluation[key as keyof Evaluation] as number | null;
        if (score == null) return null;
        return (
          <div key={key} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">{SCORE_LABELS[key]}</span>
              <span className={`font-semibold ${scoreColor(score)}`}>{score}/10</span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-muted">
              <div
                className={`h-1.5 rounded-full transition-all ${barColor(score)}`}
                style={{ width: barWidth(score) }}
              />
            </div>
            {showReasoning && reasoning[key] && (
              <p className="text-xs text-muted-foreground italic pl-1">
                {reasoning[key]}
              </p>
            )}
          </div>
        );
      })}
      {Object.keys(reasoning).length > 0 && (
        <button
          onClick={() => setShowReasoning(!showReasoning)}
          className="text-xs text-primary hover:underline mt-1"
        >
          {showReasoning ? "Hide reasoning" : "Show score reasoning"}
        </button>
      )}
    </div>
  );
}

function DraftCard({
  draft,
  onUpdate,
  onDelete,
}: {
  draft: Draft;
  onUpdate: (updated: Draft) => void;
  onDelete: (id: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [editContent, setEditContent] = useState(draft.content);
  const [saving, setSaving] = useState(false);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [showTrace, setShowTrace] = useState(false);
  const [traceData, setTraceData] = useState<Draft | null>(null);
  const [traceLoading, setTraceLoading] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const latestEval = draft.evaluations?.length
    ? draft.evaluations.reduce((latest, e) =>
        e.revision_number > latest.revision_number ? e : latest
      )
    : null;

  const scores: Record<string, number> = draft.final_scores_json
    ? JSON.parse(draft.final_scores_json)
    : {};

  useEffect(() => {
    setEditContent(draft.content);
  }, [draft.content]);

  useEffect(() => {
    if (editing && textareaRef.current) {
      const el = textareaRef.current;
      el.style.height = "auto";
      el.style.height = el.scrollHeight + "px";
      el.focus();
    }
  }, [editing]);

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await apiFetch<Draft>(`/drafts/${draft.id}`, {
        method: "PATCH",
        body: JSON.stringify({ content: editContent }),
      });
      onUpdate(updated);
      setEditing(false);
    } catch {
      // keep editing mode open on failure
    } finally {
      setSaving(false);
    }
  };

  const handleAction = async (action: "approve" | "reject" | "delete") => {
    setActionLoading(action);
    try {
      if (action === "delete") {
        await apiFetch(`/drafts/${draft.id}`, { method: "DELETE" });
        onDelete(draft.id);
        return;
      }
      const updated = await apiFetch<Draft>(`/drafts/${draft.id}/${action}`, {
        method: "POST",
      });
      onUpdate(updated);
    } catch {
      // silent failure
    } finally {
      setActionLoading(null);
    }
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(draft.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleShowTrace = async () => {
    if (showTrace) {
      setShowTrace(false);
      return;
    }
    if (!traceData) {
      setTraceLoading(true);
      try {
        const full = await apiFetch<Draft>(`/drafts/${draft.id}`);
        setTraceData(full);
      } catch {
        // silently fail
      } finally {
        setTraceLoading(false);
      }
    }
    setShowTrace(true);
  };

  return (
    <Card className="w-full">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="text-base font-medium">
            {draft.source_title || "Untitled"}
          </CardTitle>
          <div className="flex items-center gap-2">
            <Badge variant={statusBadgeVariant(draft.status)} className="text-xs">
              {statusLabel(draft.status)}
            </Badge>
            {draft.final_overall_score != null && (
              <span
                className={`text-xl font-bold ${scoreColor(draft.final_overall_score)}`}
              >
                {draft.final_overall_score.toFixed(1)}
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1.5 mt-1">
          <Badge variant="outline" className="text-xs capitalize">
            {draft.source_type}
          </Badge>
          {draft.angle_type && (
            <Badge variant="secondary" className="text-xs">
              {draft.angle_type.replace(/_/g, " ")}
            </Badge>
          )}
          <span className="text-xs text-muted-foreground ml-auto">
            {draft.character_count} chars {"\u00B7"} {draft.revision_count} revision{draft.revision_count !== 1 ? "s" : ""}
            {draft.has_caveats && (
              <span className="text-yellow-600 ml-1" title={draft.caveat_notes || ""}>
                {"\u00B7"} Has caveats
              </span>
            )}
          </span>
        </div>
      </CardHeader>

      <CardContent className="space-y-4 pt-0">
        {/* Two-column layout: content left, scores right */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Content - takes 2/3 */}
          <div className="lg:col-span-2">
            {editing ? (
              <div className="space-y-2">
                <textarea
                  ref={textareaRef}
                  value={editContent}
                  onChange={(e) => {
                    setEditContent(e.target.value);
                    e.target.style.height = "auto";
                    e.target.style.height = e.target.scrollHeight + "px";
                  }}
                  className="w-full min-h-[250px] rounded-md border bg-background p-4 text-sm leading-relaxed resize-none focus:outline-none focus:ring-2 focus:ring-primary"
                />
                <div className="flex items-center justify-between">
                  <span className="text-xs text-muted-foreground">
                    {editContent.length} chars
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setEditContent(draft.content);
                        setEditing(false);
                      }}
                    >
                      Cancel
                    </Button>
                    <Button size="sm" onClick={handleSave} disabled={saving}>
                      {saving ? "Saving..." : "Save"}
                    </Button>
                  </div>
                </div>
              </div>
            ) : (
              <div
                className="whitespace-pre-wrap text-sm leading-relaxed cursor-pointer hover:bg-muted/50 rounded-md p-3 transition-colors border border-transparent hover:border-muted"
                onClick={() => setEditing(true)}
                title="Click to edit"
              >
                {draft.content}
              </div>
            )}
          </div>

          {/* Scores - takes 1/3 */}
          <div className="space-y-3">
            <h3 className="text-sm font-medium">Score Breakdown</h3>
            {latestEval ? (
              <ScoreBreakdown evaluation={latestEval} />
            ) : Object.keys(scores).length > 0 ? (
              <div className="space-y-2">
                {SCORE_KEYS.map((key) => {
                  const score = scores[key];
                  if (score == null) return null;
                  return (
                    <div key={key} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-muted-foreground">{SCORE_LABELS[key]}</span>
                        <span className={`font-semibold ${scoreColor(score)}`}>{score}/10</span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-muted">
                        <div
                          className={`h-1.5 rounded-full ${barColor(score)}`}
                          style={{ width: barWidth(score) }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">No scores available</p>
            )}
          </div>
        </div>

        {/* Agent trace toggle */}
        <button
          onClick={handleShowTrace}
          className="text-xs text-primary hover:underline text-left"
        >
          {showTrace ? "Hide agent trace" : "View agent trace"}
        </button>

        {showTrace && (
          <div className="rounded-md border bg-muted/30 p-3 space-y-2 text-xs">
            {traceLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-3 w-full" />
                <Skeleton className="h-3 w-3/4" />
              </div>
            ) : traceData?.agent_trace?.length ? (
              traceData.agent_trace.map((t, i) => (
                <div key={i} className="flex items-start gap-2">
                  <span
                    className={`mt-0.5 ${t.success ? "text-green-600" : "text-red-500"}`}
                  >
                    {t.success ? "\u2713" : "\u2717"}
                  </span>
                  <div className="flex-1 min-w-0">
                    <span className="font-medium capitalize">
                      {t.agent_name.replace(/_/g, " ")}
                    </span>
                    {t.latency_ms != null && (
                      <span className="text-muted-foreground ml-1">
                        ({(t.latency_ms / 1000).toFixed(1)}s)
                      </span>
                    )}
                    {t.output_summary && (
                      <p className="text-muted-foreground mt-0.5 truncate">
                        {t.output_summary}
                      </p>
                    )}
                    {t.error_message && (
                      <p className="text-red-500 mt-0.5">{t.error_message}</p>
                    )}
                  </div>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground">No trace data available.</p>
            )}

            {(traceData || draft).evaluations?.length > 0 && (
              <div className="mt-2 pt-2 border-t space-y-2">
                <p className="font-medium">Judge feedback by round:</p>
                {(traceData || draft).evaluations.map((ev) => (
                  <div key={ev.id} className="pl-2 border-l-2 border-muted">
                    <div className="flex items-center gap-2">
                      <span className="font-medium">Round {ev.revision_number}</span>
                      <span className={`${scoreColor(ev.overall_score || 0)}`}>
                        {ev.overall_score?.toFixed(1)}
                      </span>
                      <Badge
                        variant={ev.decision === "APPROVE" ? "default" : "secondary"}
                        className="text-xs"
                      >
                        {ev.decision}
                      </Badge>
                    </div>
                    {ev.feedback && (
                      <p className="text-muted-foreground mt-0.5">{ev.feedback}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <Separator />

        {/* Action buttons */}
        <div className="flex items-center gap-2">
          {!editing && (
            <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
              Edit
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={handleCopy}>
            {copied ? "Copied!" : "Copy"}
          </Button>
          {draft.status !== "posted" && (
            <Button
              size="sm"
              onClick={() => handleAction("approve")}
              disabled={actionLoading === "approve"}
              className="bg-green-600 hover:bg-green-700 text-white"
            >
              {actionLoading === "approve" ? "..." : "Approve"}
            </Button>
          )}
          {draft.status !== "rejected" && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleAction("reject")}
              disabled={actionLoading === "reject"}
            >
              {actionLoading === "reject" ? "..." : "Reject"}
            </Button>
          )}
          <Button
            variant="destructive"
            size="sm"
            onClick={() => handleAction("delete")}
            disabled={actionLoading === "delete"}
            className="ml-auto"
          >
            {actionLoading === "delete" ? "..." : "Delete"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function DateCarousel({
  dateLabel,
  drafts,
  onUpdate,
  onDelete,
}: {
  dateLabel: string;
  drafts: Draft[];
  onUpdate: (updated: Draft) => void;
  onDelete: (id: string) => void;
}) {
  const [currentIndex, setCurrentIndex] = useState(0);

  // Clamp index when drafts change (e.g. after delete)
  useEffect(() => {
    if (currentIndex >= drafts.length && drafts.length > 0) {
      setCurrentIndex(drafts.length - 1);
    }
  }, [drafts.length, currentIndex]);

  if (drafts.length === 0) return null;

  const hasPrev = currentIndex > 0;
  const hasNext = currentIndex < drafts.length - 1;
  const current = drafts[currentIndex];

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">{dateLabel}</h2>
        <span className="text-sm text-muted-foreground">
          {currentIndex + 1} of {drafts.length} draft{drafts.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="relative flex items-start gap-3">
        {/* Left arrow */}
        <button
          onClick={() => setCurrentIndex((i) => i - 1)}
          disabled={!hasPrev}
          className={`flex-shrink-0 mt-8 w-10 h-10 rounded-full border shadow-sm flex items-center justify-center transition-colors ${
            hasPrev
              ? "bg-background hover:bg-muted cursor-pointer"
              : "bg-muted/50 text-muted-foreground/30 cursor-not-allowed"
          }`}
          aria-label="Previous draft"
        >
          {"\u2190"}
        </button>

        {/* Current draft card - full width */}
        <div className="flex-1 min-w-0">
          <DraftCard
            key={current.id}
            draft={current}
            onUpdate={onUpdate}
            onDelete={onDelete}
          />
        </div>

        {/* Right arrow */}
        <button
          onClick={() => setCurrentIndex((i) => i + 1)}
          disabled={!hasNext}
          className={`flex-shrink-0 mt-8 w-10 h-10 rounded-full border shadow-sm flex items-center justify-center transition-colors ${
            hasNext
              ? "bg-background hover:bg-muted cursor-pointer"
              : "bg-muted/50 text-muted-foreground/30 cursor-not-allowed"
          }`}
          aria-label="Next draft"
        >
          {"\u2192"}
        </button>
      </div>
    </div>
  );
}

// --- Main Page ---

export default function LibraryPage() {
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);

  const loadDrafts = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<{ drafts: Draft[]; total: number }>("/drafts?status=draft");
      setDrafts(data.drafts);
    } catch {
      // silently fail
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDrafts();
  }, [loadDrafts]);

  const handleUpdate = (updated: Draft) => {
    // If draft was approved or rejected, remove it from the list
    if (updated.status !== "draft") {
      setDrafts((prev) => prev.filter((d) => d.id !== updated.id));
    } else {
      setDrafts((prev) =>
        prev.map((d) => (d.id === updated.id ? { ...d, ...updated } : d))
      );
    }
  };

  const handleDelete = (id: string) => {
    setDrafts((prev) => prev.filter((d) => d.id !== id));
  };

  const grouped = groupByDate(drafts);
  const sortedDates = Array.from(grouped.keys()).sort((a, b) => b.localeCompare(a));

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold">Content Library</h1>
        <p className="text-muted-foreground">
          Review, edit, and approve your generated LinkedIn post drafts.
        </p>
      </div>

      {/* Content */}
      {loading ? (
        <div className="space-y-6">
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-[400px] w-full rounded-xl" />
        </div>
      ) : drafts.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <p className="text-lg font-medium">No drafts yet</p>
            <p className="text-muted-foreground mt-1">
              Go to Create to generate your first batch of LinkedIn posts.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-10">
          {sortedDates.map((date) => (
            <DateCarousel
              key={date}
              dateLabel={formatDate(grouped.get(date)![0].created_at)}
              drafts={grouped.get(date)!}
              onUpdate={handleUpdate}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}
    </div>
  );
}
