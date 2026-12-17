<script lang="ts">
  interface Props {
    theme: "light" | "dark";
    onToggleTheme: () => void;
  }

  let { theme, onToggleTheme }: Props = $props();
</script>

<header class="border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]">
  <div class="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
    <div class="flex items-center gap-3">
      <div
        class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[var(--accent)] text-[var(--accent-ink)]"
        aria-hidden="true"
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
          <path d="M12 4v11" />
          <path d="M7.5 11.5L12 16l4.5-4.5" />
          <path d="M5 19.5h14" />
        </svg>
      </div>
      <div>
        <div class="flex items-baseline gap-2">
          <span class="font-[var(--font-display)] text-xl font-bold tracking-tight text-[var(--text-primary)]">
            KlipBox
          </span>
          <span class="hidden text-xs font-medium text-[var(--text-secondary)] sm:inline">
            Video & Foto Capture Bench
          </span>
        </div>
      </div>
    </div>

    <button
      type="button"
      onclick={onToggleTheme}
      aria-pressed={theme === "dark"}
      aria-label={theme === "dark" ? "Aktifkan mode terang" : "Aktifkan mode gelap"}
      class="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[var(--border-control)] bg-[var(--bg-surface)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] active:translate-y-px"
    >
      {#if theme === "dark"}
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
        </svg>
        <span>Mode Terang</span>
      {:else}
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z" />
        </svg>
        <span>Mode Gelap</span>
      {/if}
    </button>
  </div>
</header>
