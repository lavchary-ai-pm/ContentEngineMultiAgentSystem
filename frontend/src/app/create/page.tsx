"use client";

import { useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { apiFetch, getSSEUrl } from "@/lib/api";
import type { SourceInput, Batch } from "@/lib/types";

interface SourceRow {
  id: number;
  source_type: "youtube" | "article" | "text";
  content: string;
}

interface PipelineStep {
  agent: string;
  status: "pending" | "running" | "completed" | "failed";
  summary?: string;
  duration_ms?: number;
  score?: number;
  decision?: string;
}

interface SourceProgress {
  source_id: string;
  title: string;
  source_type: string;
  status: "pending" | "processing" | "completed" | "failed" | "skipped";
  steps: PipelineStep[];
  final_score?: number;
  draft_id?: string;
  error?: string;
}

export default function CreatePage() {
  const router = useRouter();
  const [sources, setSources] = useState<SourceRow[]>([
    { id: 1, source_type: "youtube", content: "" },
  ]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pipelineActive, setPipelineActive] = useState(false);
  const [pipelineStatus, setPipelineStatus] = useState<"idle" | "running" | "completed" | "failed">("idle");
  const [sourceProgress, setSourceProgress] = useState<SourceProgress[]>([]);
  const [totalDrafts, setTotalDrafts] = useState(0);

  const addSource = () => {
    if (sources.length >= 5) return;
    setSources([
      ...sources,
      { id: Date.now(), source_type: "youtube", content: "" },
    ]);
  };

  const removeSource = (id: number) => {
    if (sources.length <= 1) return;
    setSources(sources.filter((s) => s.id !== id));
  };

  const updateSource = (id: number, field: keyof SourceRow, value: string) => {
    setSources(
      sources.map((s) => (s.id === id ? { ...s, [field]: value } : s))
    );
  };

  const connectSSE = useCallback((batchId: string) => {
    const es = new EventSource(getSSEUrl(batchId));

    es.addEventListener("batch_started", (e) => {
      const data = JSON.parse(e.data);
      setPipelineStatus("running");
    });

    es.addEventListener("source_started", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) => {
        const existing = prev.find((s) => s.source_id === data.source_id);
        if (existing) {
          return prev.map((s) =>
            s.source_id === data.source_id
              ? { ...s, status: "processing" as const }
              : s
          );
        }
        return [
          ...prev,
          {
            source_id: data.source_id,
            title: data.title || `Source ${data.source_index + 1}`,
            source_type: data.source_type || "text",
            status: "processing" as const,
            steps: [],
          },
        ];
      });
    });

    es.addEventListener("agent_started", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) =>
        prev.map((s) =>
          s.source_id === data.source_id
            ? {
                ...s,
                steps: [
                  ...s.steps.filter((st) => st.agent !== data.agent),
                  { agent: data.agent, status: "running" as const },
                ],
              }
            : s
        )
      );
    });

    es.addEventListener("agent_completed", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) =>
        prev.map((s) =>
          s.source_id === data.source_id
            ? {
                ...s,
                steps: s.steps.map((st) =>
                  st.agent === data.agent
                    ? {
                        ...st,
                        status: "completed" as const,
                        summary: data.summary,
                        duration_ms: data.duration_ms,
                        score: data.score,
                        decision: data.decision,
                      }
                    : st
                ),
              }
            : s
        )
      );
    });

    es.addEventListener("agent_failed", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) =>
        prev.map((s) =>
          s.source_id === data.source_id
            ? {
                ...s,
                steps: s.steps.map((st) =>
                  st.agent === data.agent
                    ? { ...st, status: "failed" as const, summary: data.error }
                    : st
                ),
              }
            : s
        )
      );
    });

    es.addEventListener("revision_started", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) =>
        prev.map((s) =>
          s.source_id === data.source_id
            ? {
                ...s,
                steps: [
                  ...s.steps,
                  {
                    agent: `revision_${data.round}`,
                    status: "running" as const,
                    summary: `Revising (score: ${data.judge_score}) - ${data.feedback_summary}`,
                  },
                ],
              }
            : s
        )
      );
    });

    es.addEventListener("source_completed", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) =>
        prev.map((s) =>
          s.source_id === data.source_id
            ? {
                ...s,
                status: "completed" as const,
                final_score: data.final_score,
                draft_id: data.draft_id,
              }
            : s
        )
      );
    });

    es.addEventListener("source_skipped", (e) => {
      const data = JSON.parse(e.data);
      setSourceProgress((prev) =>
        prev.map((s) =>
          s.source_id === data.source_id
            ? { ...s, status: "skipped" as const, error: data.reason }
            : s
        )
      );
    });

    es.addEventListener("batch_completed", (e) => {
      const data = JSON.parse(e.data);
      setPipelineStatus("completed");
      setTotalDrafts(data.total_drafts);
      es.close();
    });

    es.addEventListener("batch_failed", (e) => {
      const data = JSON.parse(e.data);
      setPipelineStatus("failed");
      setError(data.error || "Pipeline failed");
      es.close();
    });

    es.addEventListener("stream_end", () => {
      es.close();
    });

    es.onerror = () => {
      // EventSource will auto-reconnect, but if it keeps failing, close it
    };

    return es;
  }, []);

  const handleSubmit = async () => {
    setError(null);
    setSourceProgress([]);
    setPipelineStatus("idle");
    setTotalDrafts(0);

    const validSources = sources.filter((s) => s.content.trim());
    if (validSources.length === 0) {
      setError("Please add at least one source with content.");
      return;
    }

    setLoading(true);
    setPipelineActive(true);

    try {
      const payload: { sources: SourceInput[] } = {
        sources: validSources.map((s) => ({
          source_type: s.source_type,
          content: s.content.trim(),
        })),
      };

      const batch = await apiFetch<Batch>("/batches", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      // Trigger pipeline
      await apiFetch(`/batches/${batch.id}/run`, { method: "POST" });

      // Connect SSE
      connectSSE(batch.id);

      setLoading(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start pipeline");
      setLoading(false);
      setPipelineActive(false);
    }
  };

  const AGENT_INFO: Record<string, { name: string; action: string; step: number }> = {
    content_extraction: { name: "Content Extractor", action: "Extracting raw content from source", step: 1 },
    extractor: { name: "Extractor Agent", action: "Pulling key insights and themes", step: 2 },
    researcher: { name: "Researcher Agent", action: "Selecting the best angle for LinkedIn", step: 3 },
    writer: { name: "Writer Agent", action: "Drafting the LinkedIn post", step: 4 },
    judge: { name: "Judge Agent", action: "Scoring and evaluating the draft", step: 5 },
  };

  const statusIcon = (status: string) => {
    switch (status) {
      case "completed": return "\u2713";
      case "running": return "\u25CB";
      case "failed": return "\u2717";
      default: return "\u00B7";
    }
  };

  const statusColor = (status: string) => {
    switch (status) {
      case "completed": return "text-green-600";
      case "running": return "text-blue-500 animate-pulse";
      case "failed": return "text-red-500";
      default: return "text-muted-foreground";
    }
  };

  // Show pipeline progress
  if (pipelineActive) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Pipeline Progress</h1>
          <p className="text-muted-foreground">
            {pipelineStatus === "running"
              ? "Processing your sources through the 4-agent pipeline..."
              : pipelineStatus === "completed"
              ? `Done! ${totalDrafts} draft(s) generated.`
              : pipelineStatus === "failed"
              ? "Pipeline encountered errors."
              : "Starting pipeline..."}
          </p>
        </div>

        {sourceProgress.map((source) => (
          <Card key={source.source_id}>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                {source.status === "completed" ? (
                  <span className="text-green-600">{"\u2713"}</span>
                ) : source.status === "skipped" ? (
                  <span className="text-red-500">{"\u2717"}</span>
                ) : (
                  <span className="text-blue-500 animate-pulse">{"\u25CB"}</span>
                )}
                {source.title}
                <Badge variant="outline" className="text-xs">
                  {source.source_type}
                </Badge>
                {source.final_score && (
                  <Badge
                    variant={source.final_score >= 8 ? "default" : source.final_score >= 6 ? "secondary" : "destructive"}
                  >
                    {source.final_score.toFixed(1)}
                  </Badge>
                )}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {source.error ? (
                <p className="text-sm text-red-500">Skipped: {source.error}</p>
              ) : (
                <div className="space-y-3">
                  {source.steps.map((step, i) => {
                    const info = AGENT_INFO[step.agent];
                    const isRevision = step.agent.startsWith("revision_");
                    return (
                      <div key={i} className={`flex items-start gap-3 rounded-md p-2 ${step.status === "running" ? "bg-blue-50 dark:bg-blue-950/30" : ""}`}>
                        <span className={`mt-0.5 w-5 text-center text-base ${statusColor(step.status)}`}>
                          {statusIcon(step.status)}
                        </span>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            {info ? (
                              <>
                                <span className="text-xs text-muted-foreground">Step {info.step}</span>
                                <span className="font-semibold text-sm">{info.name}</span>
                              </>
                            ) : isRevision ? (
                              <span className="font-semibold text-sm text-yellow-600">
                                Revision Round {step.agent.split("_")[1]}
                              </span>
                            ) : (
                              <span className="font-semibold text-sm">{step.agent}</span>
                            )}
                            {step.duration_ms != null && (
                              <span className="text-xs text-muted-foreground ml-auto">
                                {(step.duration_ms / 1000).toFixed(1)}s
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground mt-0.5">
                            {step.status === "running" && info
                              ? info.action + "..."
                              : step.status === "completed" && info
                              ? info.action
                              : isRevision && step.summary
                              ? step.summary
                              : step.status === "failed" && step.summary
                              ? step.summary
                              : ""}
                          </p>
                          {step.score !== undefined && (
                            <div className="flex items-center gap-2 mt-1">
                              <Badge variant={step.score >= 7 ? "default" : "secondary"} className="text-xs">
                                Score: {step.score.toFixed(1)}
                              </Badge>
                              <Badge variant={step.decision === "APPROVE" ? "default" : "outline"} className="text-xs">
                                {step.decision}
                              </Badge>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        ))}

        {error && <p className="text-sm text-destructive">{error}</p>}

        {pipelineStatus === "completed" && (
          <div className="flex gap-3">
            <Button onClick={() => router.push("/library")}>
              View Drafts in Library
            </Button>
            <Button
              variant="outline"
              onClick={() => {
                setPipelineActive(false);
                setPipelineStatus("idle");
                setSourceProgress([]);
                setSources([{ id: 1, source_type: "youtube", content: "" }]);
              }}
            >
              Create Another Batch
            </Button>
          </div>
        )}

        {pipelineStatus === "failed" && (
          <Button
            variant="outline"
            onClick={() => {
              setPipelineActive(false);
              setPipelineStatus("idle");
              setSourceProgress([]);
            }}
          >
            Try Again
          </Button>
        )}
      </div>
    );
  }

  // Show source input form
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Create Drafts</h1>
        <p className="text-muted-foreground">
          Turn YouTube podcasts, videos, articles, and raw notes into ready-to-publish
          social media posts in minutes. Our AI extracts the key insights, finds the
          strongest angle, and writes a polished draft in your voice - scored for quality
          before you ever see it. Just review, edit if you like, and post.
        </p>
      </div>

      <div className="space-y-4">
        {sources.map((source, index) => (
          <Card key={source.id}>
            <CardContent className="pt-6">
              <div className="flex items-start gap-4">
                <div className="flex-shrink-0">
                  <Badge variant="outline">#{index + 1}</Badge>
                </div>
                <div className="flex-1 space-y-3">
                  <Select
                    value={source.source_type}
                    onValueChange={(val) =>
                      updateSource(
                        source.id,
                        "source_type",
                        val as SourceRow["source_type"]
                      )
                    }
                  >
                    <SelectTrigger className="w-48">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="youtube">YouTube URL</SelectItem>
                      <SelectItem value="article">Article URL</SelectItem>
                      <SelectItem value="text">Raw Text</SelectItem>
                    </SelectContent>
                  </Select>

                  {source.source_type === "text" ? (
                    <Textarea
                      placeholder="Paste your text content here..."
                      value={source.content}
                      onChange={(e) =>
                        updateSource(source.id, "content", e.target.value)
                      }
                      rows={4}
                    />
                  ) : (
                    <Input
                      placeholder={
                        source.source_type === "youtube"
                          ? "https://youtube.com/watch?v=..."
                          : "https://example.com/article..."
                      }
                      value={source.content}
                      onChange={(e) =>
                        updateSource(source.id, "content", e.target.value)
                      }
                    />
                  )}
                </div>
                {sources.length > 1 && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => removeSource(source.id)}
                    className="text-destructive"
                  >
                    Remove
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        ))}

        {sources.length < 5 && (
          <Button variant="outline" onClick={addSource} className="w-full">
            + Add Another Source ({sources.length}/5)
          </Button>
        )}

        {error && <p className="text-sm text-destructive">{error}</p>}

        <Button
          onClick={handleSubmit}
          disabled={loading}
          className="w-full"
          size="lg"
        >
          {loading ? "Starting Pipeline..." : "Generate Drafts"}
        </Button>
      </div>
    </div>
  );
}
