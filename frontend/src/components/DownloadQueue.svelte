<script lang="ts">
  import { formatBytes, getJobFileUrl } from "../lib/api";
  import type { DownloadJob } from "../types/media";

  export interface QueueItem {
    job: DownloadJob;
    label: string;
  }

  interface Props {
    items: QueueItem[];
    onDismiss: (jobId: string) => void;
  }

  let { items, onDismiss }: Props = $props();

  function statusLabel(status: DownloadJob["status"]): string {
    switch (status) {
      case "queued":
        return "Menunggu antrean";
      case "downloading":
        return "Mengunduh";
      case "processing":
        return "Memproses / Menggabungkan";
      case "completed":
        return "Selesai";
      case "failed":
        return "Gagal";
    }
  }
</script>

<section
  aria-labelledby="queue-heading"
  class="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5"
>
  <div class="flex items-center justify-between gap-2">
    <h2 id="queue-heading" class="font-[var(--font-display)] text-base font-semibold text-[var(--text-primary)]">
      Antrean Unduhan
    </h2>
    {#if items.length > 0}
      <span class="font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
        {items.length} tugas
      </span>
    {/if}
  </div>

  {#if items.length === 0}
    <p class="mt-3 text-sm text-[var(--text-secondary)]">
      Belum ada unduhan berjalan. Pilih format atau foto dari hasil analisis untuk memulai unduhan.
    </p>
  {:else}
    <ul class="mt-4 space-y-3">
      {#each items as entry (entry.job.job_id)}
        {@const job = entry.job}
        <li class="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-medium text-[var(--text-primary)]">
                {job.filename || entry.label}
              </p>
              <p class="mt-0.5 text-xs text-[var(--text-secondary)]">
                {statusLabel(job.status)}
                {#if job.filesize_bytes}
                  <span> | {formatBytes(job.filesize_bytes)}</span>
                {/if}
              </p>
            </div>

            <button
              type="button"
              onclick={() => onDismiss(job.job_id)}
              aria-label={`Hapus ${entry.label} dari antrean`}
              class="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded-md px-2 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              Tutup
            </button>
          </div>

          {#if job.status === "queued" || job.status === "downloading" || job.status === "processing"}
            <div class="mt-2.5">
              <div
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(job.progress)}
                aria-label={`Progres unduhan ${entry.label}`}
                class="h-2 w-full overflow-hidden rounded-full bg-[var(--bg-muted)]"
              >
                <div
                  class="h-full bg-[var(--accent)] transition-[width] duration-200"
                  style={`width: ${Math.max(4, Math.min(100, job.progress))}%`}
                ></div>
              </div>
              <div class="mt-1.5 flex items-center justify-between font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
                <span>{Math.round(job.progress)}%</span>
                <span>
                  {[job.speed, job.eta ? `ETA ${job.eta}` : null].filter(Boolean).join(" | ") || "Menyiapkan..."}
                </span>
              </div>
            </div>
          {:else if job.status === "completed"}
            <div class="mt-3 flex flex-wrap items-center justify-between gap-2">
              <span class="rounded bg-[var(--status-ok-bg)] px-2 py-1 text-xs font-medium text-[var(--status-ok-fg)]">
                Siap disimpan
              </span>
              <a
                href={getJobFileUrl(job.job_id)}
                download={job.filename || undefined}
                class="inline-flex min-h-[44px] items-center justify-center rounded-lg bg-[var(--accent)] px-3.5 py-2 text-xs font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
              >
                Simpan File
              </a>
            </div>
          {:else if job.status === "failed"}
            <div
              role="alert"
              class="mt-2.5 rounded-md bg-[var(--status-err-bg)] px-3 py-2 text-xs text-[var(--status-err-fg)]"
            >
              {job.error || "Terjadi kesalahan saat mengunduh media."}
            </div>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
</section>
