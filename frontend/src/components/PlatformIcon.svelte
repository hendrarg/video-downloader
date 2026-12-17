<script lang="ts">
  import type { Platform } from "../types/media";

  interface Props {
    platform: Platform;
    size?: number;
  }

  let { platform, size = 18 }: Props = $props();
</script>

{#if platform === "tiktok"}
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="square"
    stroke-linejoin="miter"
    aria-hidden="true"
  >
    <path d="M14 3v11.5a4.5 4.5 0 1 1-4.5-4.5c.5 0 1 .08 1.5.24" />
    <path d="M14 3c1.2 2.4 3.3 4 6 4.3" />
  </svg>
{:else if platform === "youtube"}
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="square"
    stroke-linejoin="miter"
    aria-hidden="true"
  >
    <rect x="2.5" y="5" width="19" height="14" rx="2.5" />
    <polygon points="10,9 16,12 10,15" fill="currentColor" stroke="none" />
  </svg>
{:else if platform === "facebook"}
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="square"
    stroke-linejoin="miter"
    aria-hidden="true"
  >
    <rect x="3" y="3" width="18" height="18" rx="3" />
    <path d="M15.5 8h-2a2 2 0 0 0-2 2v11" />
    <path d="M9.5 13.5h5.5" />
  </svg>
{:else if platform === "x"}
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2.1"
    stroke-linecap="square"
    aria-hidden="true"
  >
    <path d="M4 4l16 16" />
    <path d="M20 4L4 20" />
  </svg>
{:else}
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <rect x="3" y="3" width="18" height="18" rx="5" />
    <circle cx="12" cy="12" r="4" />
    <circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
  </svg>
{/if}
