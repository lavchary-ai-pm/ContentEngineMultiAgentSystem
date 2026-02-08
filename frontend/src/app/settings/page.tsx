"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { apiFetch } from "@/lib/api";
import type { StyleSettings, ExamplePost, ExamplePostsResponse } from "@/lib/types";

export default function SettingsPage() {
  const [settings, setSettings] = useState<StyleSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  // Writing examples state
  const [examples, setExamples] = useState<ExamplePost[]>([]);
  const [voiceProfile, setVoiceProfile] = useState<string | null>(null);
  const [newExampleText, setNewExampleText] = useState("");
  const [newExampleLabel, setNewExampleLabel] = useState("");
  const [addingExample, setAddingExample] = useState(false);
  const [analyzingVoice, setAnalyzingVoice] = useState(false);
  const [exampleError, setExampleError] = useState<string | null>(null);
  const [expandedExamples, setExpandedExamples] = useState<Set<string>>(new Set());

  useEffect(() => {
    apiFetch<StyleSettings>("/settings/style")
      .then(setSettings)
      .catch(() => {})
      .finally(() => setLoading(false));

    loadExamples();
  }, []);

  const loadExamples = async () => {
    try {
      const data = await apiFetch<ExamplePostsResponse>("/settings/examples");
      setExamples(data.examples);
      setVoiceProfile(data.voice_profile);
    } catch {
      // silent fail on initial load
    }
  };

  const handleSave = async () => {
    if (!settings) return;
    setSaving(true);
    setSaved(false);
    try {
      const updated = await apiFetch<StyleSettings>("/settings/style", {
        method: "PUT",
        body: JSON.stringify({
          post_length: settings.post_length,
          tone: settings.tone,
          content_angle: settings.content_angle,
          cta_style: settings.cta_style,
          emoji_usage: settings.emoji_usage,
          sentence_structure: settings.sentence_structure,
          never_use_keywords: settings.never_use_keywords,
          email_recipient: settings.email_recipient,
          app_url: settings.app_url,
        }),
      });
      setSettings(updated);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch {
      // error handling
    } finally {
      setSaving(false);
    }
  };

  const handleAddExample = async () => {
    const wordCount = newExampleText.trim().split(/\s+/).filter(Boolean).length;
    if (wordCount < 50) {
      setExampleError(`Example must be at least 50 words (currently ${wordCount})`);
      return;
    }
    if (examples.length >= 10) {
      setExampleError("Maximum 10 examples allowed");
      return;
    }

    setAddingExample(true);
    setExampleError(null);
    try {
      await apiFetch<ExamplePost>("/settings/examples", {
        method: "POST",
        body: JSON.stringify({
          content: newExampleText.trim(),
          label: newExampleLabel.trim() || null,
        }),
      });
      setNewExampleText("");
      setNewExampleLabel("");
      await loadExamples();
    } catch (err) {
      setExampleError(err instanceof Error ? err.message : "Failed to add example");
    } finally {
      setAddingExample(false);
    }
  };

  const handleDeleteExample = async (id: string) => {
    try {
      await apiFetch(`/settings/examples/${id}`, { method: "DELETE" });
      await loadExamples();
    } catch {
      // silent
    }
  };

  const handleReanalyze = async () => {
    setAnalyzingVoice(true);
    setExampleError(null);
    try {
      const result = await apiFetch<{ voice_profile: string | null; analyzed_from_count: number }>(
        "/settings/examples/analyze",
        { method: "POST" }
      );
      setVoiceProfile(result.voice_profile);
    } catch (err) {
      setExampleError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setAnalyzingVoice(false);
    }
  };

  const toggleExpanded = (id: string) => {
    setExpandedExamples((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const updateField = (field: keyof StyleSettings, value: string) => {
    if (!settings) return;
    setSettings({ ...settings, [field]: value });
  };

  if (loading || !settings) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Settings</h1>
        <div className="h-96 animate-pulse rounded bg-muted" />
      </div>
    );
  }

  const activeExampleCount = examples.filter((e) => e.is_active).length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-muted-foreground">
          Configure your writing style profile and notification preferences.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Style Profile</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <div className="space-y-2">
              <Label>Post Length</Label>
              <Select
                value={settings.post_length}
                onValueChange={(v) => updateField("post_length", v)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="short">Short (~200 words)</SelectItem>
                  <SelectItem value="medium">Medium (~600 words)</SelectItem>
                  <SelectItem value="long">Long (~800 words)</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>Tone</Label>
              <Select
                value={settings.tone}
                onValueChange={(v) => updateField("tone", v)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="formal">Formal</SelectItem>
                  <SelectItem value="conversational">Conversational</SelectItem>
                  <SelectItem value="casual">Casual</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>Content Angle Preference</Label>
              <Select
                value={settings.content_angle}
                onValueChange={(v) => updateField("content_angle", v)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="data_driven">Data-driven</SelectItem>
                  <SelectItem value="story_driven">Story-driven</SelectItem>
                  <SelectItem value="opinion_driven">Opinion-driven</SelectItem>
                  <SelectItem value="how_to">How-to / Tactical</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>CTA Style</Label>
              <Select
                value={settings.cta_style}
                onValueChange={(v) => updateField("cta_style", v)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="question">End with a question</SelectItem>
                  <SelectItem value="takeaway">End with a takeaway</SelectItem>
                  <SelectItem value="call_to_action">
                    End with a call to action
                  </SelectItem>
                  <SelectItem value="none">No CTA</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>Emoji Usage</Label>
              <Select
                value={settings.emoji_usage}
                onValueChange={(v) => updateField("emoji_usage", v)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">None</SelectItem>
                  <SelectItem value="minimal">Minimal (1-2)</SelectItem>
                  <SelectItem value="liberal">Liberal</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>Sentence Structure</Label>
              <Select
                value={settings.sentence_structure}
                onValueChange={(v) => updateField("sentence_structure", v)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="short_punchy">
                    Short punchy sentences
                  </SelectItem>
                  <SelectItem value="mixed">Mix of short and long</SelectItem>
                  <SelectItem value="flowing">Flowing paragraphs</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-2">
            <Label>Keywords/Phrases to Never Use</Label>
            <Textarea
              value={settings.never_use_keywords}
              onChange={(e) =>
                updateField("never_use_keywords", e.target.value)
              }
              placeholder="comma-separated list of words/phrases to avoid"
              rows={3}
            />
            <p className="text-xs text-muted-foreground">
              Comma-separated list. These will be checked by the Judge agent.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Writing Examples - Voice DNA */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            Writing Examples
            <Badge variant="secondary" className="text-xs font-normal">
              {examples.length}/10
            </Badge>
          </CardTitle>
          <p className="text-sm text-muted-foreground">
            Add 2-5 of your best LinkedIn posts. We will analyze them to learn your personal voice
            and match it in generated drafts.
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Existing examples */}
          {examples.length > 0 && (
            <div className="space-y-3">
              {examples.map((ex) => {
                const isExpanded = expandedExamples.has(ex.id);
                const preview = ex.content.length > 150
                  ? ex.content.slice(0, 150) + "..."
                  : ex.content;

                return (
                  <div
                    key={ex.id}
                    className="rounded-lg border bg-muted/50 p-3"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex-1 min-w-0">
                        {ex.label && (
                          <p className="text-sm font-medium mb-1">{ex.label}</p>
                        )}
                        <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                          {isExpanded ? ex.content : preview}
                        </p>
                        {ex.content.length > 150 && (
                          <button
                            onClick={() => toggleExpanded(ex.id)}
                            className="text-xs text-blue-600 hover:underline mt-1"
                          >
                            {isExpanded ? "Show less" : "Show more"}
                          </button>
                        )}
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className="text-xs text-muted-foreground">
                          {ex.word_count}w
                        </span>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-7 w-7 p-0 text-red-500 hover:text-red-700 hover:bg-red-50"
                          onClick={() => handleDeleteExample(ex.id)}
                        >
                          x
                        </Button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Add new example */}
          {examples.length < 10 && (
            <div className="space-y-3 rounded-lg border border-dashed p-4">
              <div className="space-y-2">
                <Label className="text-sm">Label (optional)</Label>
                <Input
                  value={newExampleLabel}
                  onChange={(e) => setNewExampleLabel(e.target.value)}
                  placeholder='e.g., "My best hook post"'
                  className="max-w-sm"
                />
              </div>
              <div className="space-y-2">
                <Label className="text-sm">Post content</Label>
                <Textarea
                  value={newExampleText}
                  onChange={(e) => {
                    setNewExampleText(e.target.value);
                    setExampleError(null);
                  }}
                  placeholder="Paste one of your LinkedIn posts here..."
                  rows={5}
                />
                <div className="flex items-center justify-between">
                  <p className="text-xs text-muted-foreground">
                    {newExampleText.trim().split(/\s+/).filter(Boolean).length} words
                    (minimum 50)
                  </p>
                  <Button
                    size="sm"
                    onClick={handleAddExample}
                    disabled={addingExample || !newExampleText.trim()}
                  >
                    {addingExample ? "Adding..." : "Add Example"}
                  </Button>
                </div>
              </div>
            </div>
          )}

          {exampleError && (
            <p className="text-sm text-red-600">{exampleError}</p>
          )}

          {/* Voice Profile */}
          <div className="space-y-3 pt-2">
            <div className="flex items-center justify-between">
              <Label className="text-sm font-medium">Voice Profile</Label>
              <Button
                variant="outline"
                size="sm"
                onClick={handleReanalyze}
                disabled={analyzingVoice || activeExampleCount < 2}
              >
                {analyzingVoice ? "Analyzing..." : voiceProfile ? "Re-analyze" : "Analyze Voice"}
              </Button>
            </div>

            {activeExampleCount < 2 && (
              <p className="text-sm text-muted-foreground">
                Add at least 2 examples to generate a voice profile.
              </p>
            )}

            {voiceProfile ? (
              <div className="rounded-lg border bg-green-50 dark:bg-green-950/20 p-3">
                <p className="text-sm whitespace-pre-wrap">{voiceProfile}</p>
              </div>
            ) : (
              activeExampleCount >= 2 && (
                <p className="text-sm text-muted-foreground">
                  No voice profile yet. Click &quot;Analyze Voice&quot; to generate one from your examples.
                </p>
              )
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Notifications</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label>Email Recipient</Label>
            <Input
              type="email"
              value={settings.email_recipient || ""}
              onChange={(e) => updateField("email_recipient", e.target.value)}
              placeholder="your@email.com"
            />
            <p className="text-xs text-muted-foreground">
              Receives notification when drafts are ready for review.
            </p>
          </div>
          <div className="space-y-2">
            <Label>App URL</Label>
            <Input
              value={settings.app_url}
              onChange={(e) => updateField("app_url", e.target.value)}
              placeholder="http://localhost:3000"
            />
            <p className="text-xs text-muted-foreground">
              Used in email links. Change this when deploying to production.
            </p>
          </div>
        </CardContent>
      </Card>

      <div className="flex items-center gap-4">
        <Button onClick={handleSave} disabled={saving}>
          {saving ? "Saving..." : "Save Settings"}
        </Button>
        {saved && (
          <span className="text-sm text-green-600">Settings saved.</span>
        )}
      </div>
    </div>
  );
}
