<script lang="ts">
  import type { HealthResponse } from "../types/media";

  interface Props {
    health: HealthResponse | null;
    healthError: boolean;
  }

  let { health, healthError }: Props = $props();
</script>

<footer class="mt-10 border-t border-[var(--border-subtle)] bg-[var(--bg-surface)]">
  <div class="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-4 text-xs text-[var(--text-secondary)] sm:flex-row sm:items-center sm:justify-between sm:px-6">
    <p>KlipBox memproses tautan publik TikTok, YouTube, Facebook, X, dan Instagram tanpa penyimpanan permanen.</p>

    <div class="flex flex-wrap items-center gap-3 font-[var(--font-mono)]">
      {#if healthError}
        <span class="rounded bg-[var(--status-err-bg)] px-2 py-1 text-[var(--status-err-fg)]">
          API backend tidak terhubung
        </span>
      {:else if health}
        <span
          class="rounded px-2 py-1 {health.ffmpeg
            ? 'bg-[var(--status-ok-bg)] text-[var(--status-ok-fg)]'
            : 'bg-[var(--status-warn-bg)] text-[var(--status-warn-fg)]'}"
        >
          FFmpeg: {health.ffmpeg ? "Siap" : "Tidak ada"}
        </span>
        <span
          class="rounded px-2 py-1 {health.yt_dlp
            ? 'bg-[var(--status-ok-bg)] text-[var(--status-ok-fg)]'
            : 'bg-[var(--status-err-bg)] text-[var(--status-err-fg)]'}"
        >
          yt-dlp: {health.yt_dlp ? "Siap" : "Tidak ada"}
        </span>
        <span
          class="rounded px-2 py-1 {health.gallery_dl
            ? 'bg-[var(--status-ok-bg)] text-[var(--status-ok-fg)]'
            : 'bg-[var(--status-warn-bg)] text-[var(--status-warn-fg)]'}"
        >
          gallery-dl: {health.gallery_dl ? "Siap" : "Tidak ada"}
        </span>
      {:else}
        <span>Memeriksa status engine...</span>
      {/if}
    </div>
  </div>
</footer>
