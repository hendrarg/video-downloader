<script lang="ts">
  import { onMount } from "svelte";
  import DownloadQueue, { type QueueItem } from "./components/DownloadQueue.svelte";
  import Header from "./components/Header.svelte";
  import HistoryPanel from "./components/HistoryPanel.svelte";
  import MediaPreview from "./components/MediaPreview.svelte";
  import StatusFooter from "./components/StatusFooter.svelte";
  import UrlInputCard from "./components/UrlInputCard.svelte";
  import {
    analyzeUrl,
    getHealth,
    getJobFileUrl,
    getJobStatus,
    startDownload,
    subscribeJobEvents,
  } from "./lib/api";
  import { clearHistory, loadHistory, pushHistory, removeHistoryItem } from "./lib/history";
  import type {
    AnalyzeResponse,
    DownloadJob,
    HealthResponse,
    HistoryEntry,
    MediaItem,
  } from "./types/media";

  let theme = $state<"light" | "dark">("light");
  let urlInput = $state("");
  let isAnalyzing = $state(false);
  let isStartingDownload = $state(false);
  let analyzeError = $state<string | null>(null);
  let analysis = $state<AnalyzeResponse | null>(null);
  let queue = $state<QueueItem[]>([]);
  let history = $state<HistoryEntry[]>([]);
  let health = $state<HealthResponse | null>(null);
  let healthError = $state(false);

  const activeSubscriptions = new Map<string, () => void>();
  const triggeredAutoSave = new Set<string>();

  function applyTheme(next: "light" | "dark") {
    theme = next;
    document.documentElement.classList.toggle("dark", next === "dark");
    try {
      localStorage.setItem("klipbox-theme", next);
    } catch {
      // Ignore storage failures in private browsing.
    }
  }

  function toggleTheme() {
    applyTheme(theme === "dark" ? "light" : "dark");
  }

  function triggerBrowserSave(job: DownloadJob) {
    if (job.status !== "completed" || triggeredAutoSave.has(job.job_id)) {
      return;
    }
    triggeredAutoSave.add(job.job_id);
    const link = document.createElement("a");
    link.href = getJobFileUrl(job.job_id);
    if (job.filename) {
      link.download = job.filename;
    }
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  function updateQueueJob(updated: DownloadJob) {
    queue = queue.map((entry) => (entry.job.job_id === updated.job_id ? { ...entry, job: updated } : entry));
    if (updated.status === "completed") {
      triggerBrowserSave(updated);
    }
  }

  function trackJob(job: DownloadJob, label: string) {
    queue = [{ job, label }, ...queue];
    const unsub = subscribeJobEvents(
      job.job_id,
      (latest) => {
        updateQueueJob(latest);
        if (latest.status === "completed" || latest.status === "failed") {
          activeSubscriptions.delete(job.job_id);
        }
      },
      async () => {
        // Fallback single status poll if SSE disconnects unexpectedly.
        try {
          const latest = await getJobStatus(job.job_id);
          updateQueueJob(latest);
        } catch {
          // Keep existing job state.
        }
      }
    );
    activeSubscriptions.set(job.job_id, unsub);
  }

  async function handleAnalyze(targetUrl: string) {
    if (!targetUrl) {
      analyzeError = "Masukkan URL postingan terlebih dahulu.";
      return;
    }
    analyzeError = null;
    isAnalyzing = true;
    try {
      const result = await analyzeUrl(targetUrl);
      analysis = result;
      history = pushHistory({
        url: result.original_url,
        platform: result.platform,
        title: result.title,
        author: result.author,
        itemCount: result.items.length,
        analyzedAt: new Date().toISOString(),
      });
    } catch (err) {
      analyzeError = err instanceof Error ? err.message : "Terjadi kesalahan saat menganalisis URL.";
    } finally {
      isAnalyzing = false;
    }
  }

  async function handleDownloadSingle(item: MediaItem, formatId?: string | null, audioOnly = false) {
    if (!analysis) return;
    isStartingDownload = true;
    analyzeError = null;
    try {
      const job = await startDownload({
        analysis_id: analysis.analysis_id,
        item_indices: [item.index],
        format_id: formatId ?? null,
        audio_only: audioOnly,
        as_zip: false,
      });
      const label = item.title || analysis.title;
      trackJob(job, audioOnly ? `${label} (MP3)` : label);
    } catch (err) {
      analyzeError = err instanceof Error ? err.message : "Gagal memulai unduhan.";
    } finally {
      isStartingDownload = false;
    }
  }

  async function handleDownloadZip(itemIndices: number[]) {
    if (!analysis || itemIndices.length === 0) return;
    isStartingDownload = true;
    analyzeError = null;
    try {
      const job = await startDownload({
        analysis_id: analysis.analysis_id,
        item_indices: itemIndices,
        as_zip: true,
      });
      trackJob(job, `${analysis.title} (${itemIndices.length} item ZIP)`);
    } catch (err) {
      analyzeError = err instanceof Error ? err.message : "Gagal membuat arsip unduhan ZIP.";
    } finally {
      isStartingDownload = false;
    }
  }

  function handleDismissJob(jobId: string) {
    const unsub = activeSubscriptions.get(jobId);
    if (unsub) {
      unsub();
      activeSubscriptions.delete(jobId);
    }
    queue = queue.filter((item) => item.job.job_id !== jobId);
  }

  function handleSelectHistoryUrl(url: string) {
    urlInput = url;
    handleAnalyze(url);
  }

  onMount(() => {
    theme = document.documentElement.classList.contains("dark") ? "dark" : "light";
    history = loadHistory();
    getHealth()
      .then((res) => {
        health = res;
        healthError = false;
      })
      .catch(() => {
        healthError = true;
      });

    return () => {
      for (const unsub of activeSubscriptions.values()) {
        unsub();
      }
      activeSubscriptions.clear();
    };
  });
</script>

<div class="flex min-h-screen flex-col">
  <Header {theme} onToggleTheme={toggleTheme} />

  <main class="mx-auto w-full max-w-6xl flex-1 space-y-6 px-4 py-6 sm:px-6 sm:py-8">
    <UrlInputCard
      url={urlInput}
      {isAnalyzing}
      errorMessage={analyzeError}
      onSubmit={handleAnalyze}
      onChangeUrl={(next) => {
        urlInput = next;
        if (analyzeError) analyzeError = null;
      }}
    />

    <div class="grid gap-6 lg:grid-cols-[1fr_360px]">
      <div class="min-w-0">
        <MediaPreview
          {analysis}
          {isAnalyzing}
          {isStartingDownload}
          onDownloadSingle={handleDownloadSingle}
          onDownloadZip={handleDownloadZip}
        />
      </div>

      <aside class="min-w-0 space-y-6" aria-label="Antrean dan riwayat">
        <DownloadQueue items={queue} onDismiss={handleDismissJob} />
        <HistoryPanel
          entries={history}
          onSelectUrl={handleSelectHistoryUrl}
          onRemove={(url) => {
            history = removeHistoryItem(url);
          }}
          onClearAll={() => {
            history = clearHistory();
          }}
        />
      </aside>
    </div>
  </main>

  <StatusFooter {health} {healthError} />
</div>
