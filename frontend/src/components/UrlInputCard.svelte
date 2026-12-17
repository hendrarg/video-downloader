<script lang="ts">
  import { detectPlatformFromUrl, PLATFORM_LABELS } from "../lib/api";
  import type { Platform } from "../types/media";
  import PlatformIcon from "./PlatformIcon.svelte";

  interface Props {
    url: string;
    isAnalyzing: boolean;
    errorMessage: string | null;
    onSubmit: (url: string) => void;
    onChangeUrl: (next: string) => void;
  }

  let { url, isAnalyzing, errorMessage, onSubmit, onChangeUrl }: Props = $props();

  let pasteNotice = $state<string | null>(null);

  const detectedPlatform = $derived(detectPlatformFromUrl(url));
  const supportedPlatforms: Platform[] = ["tiktok", "youtube", "facebook", "x", "instagram"];

  function handleFormSubmit(event: SubmitEvent) {
    event.preventDefault();
    pasteNotice = null;
    onSubmit(url.trim());
  }

  async function handlePasteClick() {
    pasteNotice = null;
    if (!navigator.clipboard?.readText) {
      pasteNotice = "Browser memblokir baca clipboard otomatis. Tempel manual dengan Ctrl+V.";
      return;
    }
    try {
      const text = await navigator.clipboard.readText();
      if (!text.trim()) {
        pasteNotice = "Clipboard kosong. Salin tautan video atau foto terlebih dahulu.";
        return;
      }
      onChangeUrl(text.trim());
    } catch {
      pasteNotice = "Izin clipboard ditolak. Tempel tautan langsung ke kolom input dengan Ctrl+V.";
    }
  }

  function handleClear() {
    pasteNotice = null;
    onChangeUrl("");
  }
</script>

<section
  aria-labelledby="capture-heading"
  class="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 shadow-sm sm:p-7"
>
  <div class="mb-5 flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
    <div>
      <h1
        id="capture-heading"
        class="font-[var(--font-display)] text-2xl font-bold tracking-tight text-[var(--text-primary)] sm:text-3xl"
      >
        Unduh Video & Foto Publik
      </h1>
      <p class="mt-1 text-sm text-[var(--text-secondary)] sm:text-base">
        Tempel tautan postingan publik untuk melihat pratinjau media dan memilih resolusi MP4, foto asli, atau audio MP3.
      </p>
    </div>

    <div class="flex flex-wrap items-center gap-1.5" aria-label="Platform yang didukung">
      {#each supportedPlatforms as platform (platform)}
        <span
          class="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors {detectedPlatform === platform
            ? 'border-[var(--accent)] bg-[var(--bg-muted)] text-[var(--accent-text)]'
            : 'border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-[var(--text-secondary)]'}"
        >
          <PlatformIcon {platform} size={13} />
          <span>{PLATFORM_LABELS[platform]}</span>
        </span>
      {/each}
    </div>
  </div>

  <form onsubmit={handleFormSubmit} class="space-y-3" novalidate>
    <div class="flex flex-col gap-1.5">
      <div class="flex items-center justify-between gap-2">
        <label for="media-url-input" class="text-sm font-medium text-[var(--text-primary)]">
          Tautan Postingan
        </label>
        {#if detectedPlatform}
          <span class="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent-text)]">
            <PlatformIcon platform={detectedPlatform} size={13} />
            <span>Terdeteksi: {PLATFORM_LABELS[detectedPlatform]}</span>
          </span>
        {/if}
      </div>

      <div class="flex flex-col gap-2.5 sm:flex-row">
        <div class="relative flex-1">
          <input
            id="media-url-input"
            type="url"
            inputmode="url"
            autocomplete="off"
            spellcheck="false"
            value={url}
            oninput={(e) => onChangeUrl((e.currentTarget as HTMLInputElement).value)}
            placeholder="https://www.tiktok.com/... atau https://x.com/..."
            aria-describedby={errorMessage ? "url-error-text" : undefined}
            class="min-h-[46px] w-full rounded-lg border border-[var(--border-control)] bg-[var(--bg-canvas)] px-3.5 py-2.5 font-[var(--font-mono)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)]"
          />
        </div>

        <div class="flex flex-wrap gap-2 sm:flex-nowrap">
          <button
            type="button"
            onclick={handlePasteClick}
            disabled={isAnalyzing}
            class="inline-flex min-h-[46px] items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] active:translate-y-px disabled:opacity-50"
          >
            Tempel
          </button>

          {#if url.trim().length > 0}
            <button
              type="button"
              onclick={handleClear}
              disabled={isAnalyzing}
              aria-label="Bersihkan kolom tautan"
              class="inline-flex min-h-[46px] items-center justify-center rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] active:translate-y-px disabled:opacity-50"
            >
              Hapus
            </button>
          {/if}

          <button
            type="submit"
            disabled={isAnalyzing || url.trim().length === 0}
            class="inline-flex min-h-[46px] flex-1 items-center justify-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)] active:translate-y-px disabled:opacity-50 sm:flex-none"
          >
            {#if isAnalyzing}
              <svg class="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true">
                <path d="M12 3a9 9 0 1 0 9 9" />
              </svg>
              <span>Menganalisis...</span>
            {:else}
              <span>Analisis Tautan</span>
            {/if}
          </button>
        </div>
      </div>
    </div>

    {#if pasteNotice}
      <p class="text-sm text-[var(--text-secondary)]" role="status">
        {pasteNotice}
      </p>
    {/if}

    {#if errorMessage}
      <div
        id="url-error-text"
        role="alert"
        class="flex items-start gap-2.5 rounded-lg border border-[var(--status-err-fg)]/30 bg-[var(--status-err-bg)] px-3.5 py-2.5 text-sm text-[var(--status-err-fg)]"
      >
        <svg class="mt-0.5 h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M12 8v5M12 16.5v.5" />
        </svg>
        <div>
          <p class="font-medium">Gagal menganalisis tautan</p>
          <p class="mt-0.5">{errorMessage}</p>
        </div>
      </div>
    {/if}
  </form>
</section>
