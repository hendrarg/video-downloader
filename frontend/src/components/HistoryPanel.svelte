<script lang="ts">
  import { PLATFORM_LABELS } from "../lib/api";
  import type { HistoryEntry } from "../types/media";
  import PlatformIcon from "./PlatformIcon.svelte";

  interface Props {
    entries: HistoryEntry[];
    onSelectUrl: (url: string) => void;
    onRemove: (url: string) => void;
    onClearAll: () => void;
  }

  let { entries, onSelectUrl, onRemove, onClearAll }: Props = $props();
</script>

<section
  aria-labelledby="history-heading"
  class="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5"
>
  <div class="flex items-center justify-between gap-2">
    <h2 id="history-heading" class="font-[var(--font-display)] text-base font-semibold text-[var(--text-primary)]">
      Riwayat Terakhir
    </h2>
    {#if entries.length > 0}
      <button
        type="button"
        onclick={onClearAll}
        class="inline-flex min-h-[36px] items-center rounded-md px-2 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
      >
        Bersihkan
      </button>
    {/if}
  </div>

  {#if entries.length === 0}
    <p class="mt-3 text-sm text-[var(--text-secondary)]">
      Tautan yang berhasil dianalisis akan tersimpan di browser ini agar mudah dibuka ulang.
    </p>
  {:else}
    <ul class="mt-4 space-y-2.5">
      {#each entries as entry (entry.url)}
        <li class="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3">
          <div class="flex items-center justify-between gap-2">
            <span class="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)]">
              <PlatformIcon platform={entry.platform} size={13} />
              <span>{PLATFORM_LABELS[entry.platform] || entry.platform}</span>
            </span>
            <button
              type="button"
              onclick={() => onRemove(entry.url)}
              aria-label={`Hapus ${entry.title} dari riwayat`}
              class="inline-flex min-h-[32px] items-center rounded px-2 text-xs text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              Hapus
            </button>
          </div>
          <p class="mt-1 line-clamp-2 text-sm font-medium text-[var(--text-primary)]">
            {entry.title}
          </p>
          <div class="mt-2.5 flex items-center justify-between gap-2">
            <span class="font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
              {entry.itemCount} item
            </span>
            <button
              type="button"
              onclick={() => onSelectUrl(entry.url)}
              class="inline-flex min-h-[40px] items-center rounded-md border border-[var(--border-control)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
            >
              Analisis Ulang
            </button>
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</section>
