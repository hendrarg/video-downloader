<script lang="ts">
  import { formatBytes, formatDuration, getProxyImageUrl, PLATFORM_LABELS } from "../lib/api";
  import type { AnalyzeResponse, MediaItem } from "../types/media";
  import PlatformIcon from "./PlatformIcon.svelte";

  interface Props {
    analysis: AnalyzeResponse | null;
    isAnalyzing: boolean;
    isStartingDownload: boolean;
    onDownloadSingle: (item: MediaItem, formatId?: string | null, audioOnly?: boolean) => void;
    onDownloadZip: (itemIndices: number[]) => void;
  }

  let { analysis, isAnalyzing, isStartingDownload, onDownloadSingle, onDownloadZip }: Props = $props();

  let selectedFormats = $state<Record<number, string>>({});
  let selectedPhotoIndices = $state<number[]>([]);
  let lightboxUrl = $state<string | null>(null);
  let lightboxTitle = $state<string>("");
  let lastTriggerEl: HTMLElement | null = null;

  const videoItems = $derived(analysis ? analysis.items.filter((i) => i.type === "video") : []);
  const photoItems = $derived(analysis ? analysis.items.filter((i) => i.type === "photo") : []);
  const audioItems = $derived(analysis ? analysis.items.filter((i) => i.type === "audio") : []);

  $effect(() => {
    if (!analysis) {
      selectedFormats = {};
      selectedPhotoIndices = [];
      return;
    }
    const defaults: Record<number, string> = {};
    for (const item of analysis.items) {
      if (item.formats.length > 0) {
        defaults[item.index] = item.formats[0].format_id;
      }
    }
    selectedFormats = defaults;
    selectedPhotoIndices = analysis.items.filter((i) => i.type === "photo").map((i) => i.index);
  });

  function togglePhotoIndex(index: number) {
    if (selectedPhotoIndices.includes(index)) {
      selectedPhotoIndices = selectedPhotoIndices.filter((i) => i !== index);
    } else {
      selectedPhotoIndices = [...selectedPhotoIndices, index];
    }
  }

  function toggleAllPhotos() {
    if (selectedPhotoIndices.length === photoItems.length) {
      selectedPhotoIndices = [];
    } else {
      selectedPhotoIndices = photoItems.map((i) => i.index);
    }
  }

  function openLightbox(url: string, title: string, event: MouseEvent) {
    lastTriggerEl = event.currentTarget as HTMLElement;
    lightboxUrl = url;
    lightboxTitle = title;
  }

  function closeLightbox() {
    lightboxUrl = null;
    lightboxTitle = "";
    if (lastTriggerEl) {
      lastTriggerEl.focus();
      lastTriggerEl = null;
    }
  }

  function handleWindowKeydown(event: KeyboardEvent) {
    if (event.key === "Escape" && lightboxUrl) {
      closeLightbox();
    }
  }
</script>

<svelte:window onkeydown={handleWindowKeydown} />

{#if isAnalyzing}
  <section
    aria-live="polite"
    class="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6"
  >
    <div class="flex items-center gap-3">
      <svg class="h-5 w-5 animate-spin text-[var(--accent-text)]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true">
        <path d="M12 3a9 9 0 1 0 9 9" />
      </svg>
      <div>
        <h2 class="font-[var(--font-display)] text-lg font-semibold text-[var(--text-primary)]">
          Mengambil metadata media...
        </h2>
        <p class="text-sm text-[var(--text-secondary)]">
          Memeriksa format video, resolusi tersedia, dan daftar foto dari tautan.
        </p>
      </div>
    </div>
    <div class="mt-5 grid gap-4 sm:grid-cols-[240px_1fr]">
      <div class="aspect-video w-full rounded-lg bg-[var(--bg-muted)]"></div>
      <div class="space-y-3">
        <div class="h-5 w-3/4 rounded bg-[var(--bg-muted)]"></div>
        <div class="h-4 w-1/2 rounded bg-[var(--bg-muted)]"></div>
        <div class="h-11 w-48 rounded-lg bg-[var(--bg-muted)]"></div>
      </div>
    </div>
  </section>
{:else if !analysis}
  <section
    aria-label="Panduan penggunaan"
    class="rounded-xl border border-dashed border-[var(--border-control)] bg-[var(--bg-surface)] p-6"
  >
    <h2 class="font-[var(--font-display)] text-lg font-semibold text-[var(--text-primary)]">
      Belum ada media yang dianalisis
    </h2>
    <p class="mt-1.5 text-sm text-[var(--text-secondary)]">
      Masukkan URL postingan publik dari TikTok, YouTube, Facebook, X, atau Instagram di atas, lalu tekan Analisis Tautan.
    </p>
    <div class="mt-4 grid gap-3 text-sm text-[var(--text-secondary)] sm:grid-cols-2">
      <div class="rounded-lg bg-[var(--bg-muted)] p-3.5">
        <p class="font-medium text-[var(--text-primary)]">Video, Reels, dan Shorts</p>
        <p class="mt-1">Pilih kualitas MP4 yang tersedia atau ekstrak langsung ke audio MP3.</p>
      </div>
      <div class="rounded-lg bg-[var(--bg-muted)] p-3.5">
        <p class="font-medium text-[var(--text-primary)]">Foto, Album, dan Slideshow</p>
        <p class="mt-1">Pratinjau seluruh gambar lalu simpan satu per satu atau gabungkan menjadi satu arsip ZIP.</p>
      </div>
    </div>
  </section>
{:else}
  <section
    aria-labelledby="preview-title"
    class="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 sm:p-6"
  >
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-4">
      <div class="flex flex-wrap items-center gap-2">
        <span class="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-muted)] px-2.5 py-1 text-xs font-semibold text-[var(--text-primary)]">
          <PlatformIcon platform={analysis.platform} size={14} />
          <span>{PLATFORM_LABELS[analysis.platform]}</span>
        </span>
        {#if analysis.author}
          <span class="text-sm font-medium text-[var(--text-primary)]">
            {analysis.author}
          </span>
        {/if}
      </div>
      <span class="font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
        Sumber: {analysis.source_engine}
      </span>
    </div>

    <h2
      id="preview-title"
      class="mt-4 font-[var(--font-display)] text-xl font-bold leading-snug text-[var(--text-primary)]"
    >
      {analysis.title}
    </h2>

    {#if analysis.caption && analysis.caption !== analysis.title}
      <p class="mt-2 line-clamp-3 text-sm text-[var(--text-secondary)]">
        {analysis.caption}
      </p>
    {/if}

    {#if analysis.warnings.length > 0}
      <div
        role="status"
        class="mt-4 rounded-lg border border-[var(--status-warn-fg)]/30 bg-[var(--status-warn-bg)] px-3.5 py-2.5 text-sm text-[var(--status-warn-fg)]"
      >
        {#each analysis.warnings as warning}
          <p>{warning}</p>
        {/each}
      </div>
    {/if}

    {#if videoItems.length > 0}
      <div class="mt-5 space-y-5">
        {#each videoItems as item (item.index)}
          <div class="grid gap-4 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4 md:grid-cols-[260px_1fr]">
            <div class="overflow-hidden rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-muted)]">
              {#if item.thumbnail_url}
                <img
                  src={getProxyImageUrl(item.thumbnail_url)}
                  alt={`Thumbnail untuk ${item.title || analysis.title}`}
                  width="640"
                  height="360"
                  fetchpriority="high"
                  class="aspect-video h-full w-full object-cover"
                />
              {:else}
                <div class="flex aspect-video w-full items-center justify-center text-xs text-[var(--text-secondary)]">
                  Tanpa thumbnail
                </div>
              {/if}
            </div>

            <div class="flex flex-col justify-between gap-4">
              <div>
                <div class="flex flex-wrap items-center gap-2 text-xs font-[var(--font-mono)] text-[var(--text-secondary)]">
                  <span class="rounded bg-[var(--bg-muted)] px-2 py-0.5 font-medium text-[var(--text-primary)]">
                    VIDEO
                  </span>
                  {#if item.duration_sec}
                    <span>Durasi {formatDuration(item.duration_sec)}</span>
                  {/if}
                  {#if item.width && item.height}
                    <span>{item.width}x{item.height}</span>
                  {/if}
                </div>

                {#if item.formats.length > 0}
                  <div class="mt-3">
                    <label
                      for={`format-select-${item.index}`}
                      class="block text-sm font-medium text-[var(--text-primary)]"
                    >
                      Pilih Format & Resolusi
                    </label>
                    <select
                      id={`format-select-${item.index}`}
                      value={selectedFormats[item.index] ?? item.formats[0].format_id}
                      onchange={(e) => {
                        selectedFormats = {
                          ...selectedFormats,
                          [item.index]: (e.currentTarget as HTMLSelectElement).value,
                        };
                      }}
                      class="mt-1.5 min-h-[44px] w-full rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-3 py-2 text-sm text-[var(--text-primary)]"
                    >
                      {#each item.formats as fmt (fmt.format_id)}
                        <option value={fmt.format_id}>
                          {fmt.label}{fmt.filesize_bytes ? ` (${formatBytes(fmt.filesize_bytes)})` : ""}
                        </option>
                      {/each}
                    </select>
                  </div>
                {/if}
              </div>

              <div class="flex flex-wrap gap-2.5">
                <button
                  type="button"
                  disabled={isStartingDownload}
                  onclick={() => {
                    const fmtId = selectedFormats[item.index] ?? item.formats[0]?.format_id;
                    const chosen = item.formats.find((f) => f.format_id === fmtId);
                    onDownloadSingle(item, fmtId, Boolean(chosen?.is_audio_only));
                  }}
                  class="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)] active:translate-y-px disabled:opacity-50"
                >
                  Unduh Pilihan Ini
                </button>

                {#if item.formats.some((f) => f.is_audio_only)}
                  <button
                    type="button"
                    disabled={isStartingDownload}
                    onclick={() => onDownloadSingle(item, "audio:mp3", true)}
                    class="inline-flex min-h-[44px] items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-4 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] active:translate-y-px disabled:opacity-50"
                  >
                    Unduh MP3
                  </button>
                {/if}
              </div>
            </div>
          </div>
        {/each}
      </div>
    {/if}

    {#if audioItems.length > 0}
      <div class="mt-5 space-y-3">
        {#each audioItems as item (item.index)}
          <div class="flex flex-col gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p class="text-xs font-[var(--font-mono)] text-[var(--text-secondary)]">AUDIO</p>
              <p class="font-medium text-[var(--text-primary)]">{item.title || "Audio Track"}</p>
            </div>
            <button
              type="button"
              disabled={isStartingDownload}
              onclick={() => onDownloadSingle(item, item.formats[0]?.format_id ?? null, true)}
              class="inline-flex min-h-[44px] items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-4 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] active:translate-y-px disabled:opacity-50"
            >
              Unduh Audio
            </button>
          </div>
        {/each}
      </div>
    {/if}

    {#if photoItems.length > 0}
      <div class="mt-6">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 class="font-[var(--font-display)] text-base font-semibold text-[var(--text-primary)]">
              Gambar & Thumbnail ({photoItems.length})
            </h3>
            <p class="text-xs text-[var(--text-secondary)]">
              Klik gambar untuk memperbesar, atau pilih beberapa gambar untuk diunduh sebagai arsip ZIP.
            </p>
          </div>

          {#if photoItems.length > 1}
            <div class="flex flex-wrap gap-2">
              <button
                type="button"
                onclick={toggleAllPhotos}
                class="inline-flex min-h-[44px] items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)]"
              >
                {selectedPhotoIndices.length === photoItems.length ? "Batal Pilih Semua" : "Pilih Semua"}
              </button>

              <button
                type="button"
                disabled={isStartingDownload || selectedPhotoIndices.length === 0}
                onclick={() => onDownloadZip(selectedPhotoIndices)}
                class="inline-flex min-h-[44px] items-center justify-center rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)] disabled:opacity-50"
              >
                Unduh Terpilih ({selectedPhotoIndices.length}) ZIP
              </button>
            </div>
          {/if}
        </div>

        <div class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {#each photoItems as photo (photo.index)}
            {@const proxySrc = getProxyImageUrl(photo.thumbnail_url || photo.direct_url)}
            <div class="flex flex-col overflow-hidden rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)]">
              <button
                type="button"
                onclick={(e) => openLightbox(proxySrc, photo.title || `Foto ${photo.index + 1}`, e)}
                aria-label={`Perbesar pratinjau ${photo.title || `Foto ${photo.index + 1}`}`}
                class="block w-full overflow-hidden bg-[var(--bg-muted)]"
              >
                <img
                  src={proxySrc}
                  alt={photo.title || `Foto ${photo.index + 1}`}
                  width="600"
                  height="600"
                  loading="lazy"
                  class="aspect-[4/3] w-full object-cover transition-transform duration-200 hover:scale-[1.02]"
                />
              </button>

              <div class="flex items-center justify-between gap-2 p-3">
                {#if photoItems.length > 1}
                  <label class="inline-flex min-h-[44px] items-center gap-2 text-sm text-[var(--text-primary)]">
                    <input
                      type="checkbox"
                      checked={selectedPhotoIndices.includes(photo.index)}
                      onchange={() => togglePhotoIndex(photo.index)}
                      class="h-4 w-4 accent-[var(--accent)]"
                    />
                    <span class="truncate">{photo.title || `Foto ${photo.index + 1}`}</span>
                  </label>
                {:else}
                  <span class="truncate text-sm font-medium text-[var(--text-primary)]">
                    {photo.title || "Gambar"}
                  </span>
                {/if}

                <button
                  type="button"
                  disabled={isStartingDownload}
                  onclick={() => onDownloadSingle(photo, null, false)}
                  class="inline-flex min-h-[44px] shrink-0 items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-3 py-1.5 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] disabled:opacity-50"
                >
                  Unduh
                </button>
              </div>
            </div>
          {/each}
        </div>
      </div>
    {/if}
  </section>
{/if}

{#if lightboxUrl}
  <div
    role="dialog"
    aria-modal="true"
    aria-label={`Pratinjau ${lightboxTitle}`}
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4"
  >
    <div class="relative max-h-[90vh] max-w-4xl overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3">
      <div class="mb-2 flex items-center justify-between gap-4">
        <p class="truncate text-sm font-medium text-[var(--text-primary)]">{lightboxTitle}</p>
        <button
          type="button"
          onclick={closeLightbox}
          aria-label="Tutup pratinjau gambar"
          class="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-canvas)] px-3 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
        >
          Tutup
        </button>
      </div>
      <img
        src={lightboxUrl}
        alt={lightboxTitle}
        width="1200"
        height="900"
        class="max-h-[75vh] w-auto rounded-lg object-contain"
      />
    </div>
  </div>
{/if}
