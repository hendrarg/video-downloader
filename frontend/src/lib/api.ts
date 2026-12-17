import type {
  AnalyzeResponse,
  DownloadJob,
  DownloadRequest,
  HealthResponse,
  Platform,
} from "../types/media";

const API_BASE = ((import.meta.env.VITE_API_BASE_URL as string | undefined) || "").replace(/\/$/, "");

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export const PLATFORM_LABELS: Record<Platform, string> = {
  tiktok: "TikTok",
  youtube: "YouTube",
  facebook: "Facebook",
  x: "X",
  instagram: "Instagram",
};

const PLATFORM_HOSTS: Array<[Platform, string[]]> = [
  ["tiktok", ["tiktok.com", "vm.tiktok.com", "vt.tiktok.com"]],
  ["youtube", ["youtube.com", "youtu.be", "music.youtube.com"]],
  ["facebook", ["facebook.com", "fb.watch", "fb.com"]],
  ["x", ["x.com", "twitter.com", "t.co"]],
  ["instagram", ["instagram.com", "instagr.am"]],
];

export function detectPlatformFromUrl(rawUrl: string): Platform | null {
  const trimmed = rawUrl.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    const host = parsed.hostname.toLowerCase().replace(/\.$/, "");
    for (const [platform, suffixes] of PLATFORM_HOSTS) {
      if (suffixes.some((s) => host === s || host.endsWith(`.${s}`))) {
        return platform;
      }
    }
    return null;
  } catch {
    return null;
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string };
    if (payload.detail) return payload.detail;
  } catch {
    // Fallback to HTTP status text when response body is not JSON.
  }
  return `Request failed with status ${response.status}.`;
}

export async function analyzeUrl(url: string): Promise<AnalyzeResponse> {
  const res = await fetch(apiUrl("/api/analyze"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as AnalyzeResponse;
}

export async function startDownload(payload: DownloadRequest): Promise<DownloadJob> {
  const res = await fetch(apiUrl("/api/download"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as DownloadJob;
}

export function subscribeJobEvents(
  jobId: string,
  onUpdate: (job: DownloadJob) => void,
  onError?: () => void
): () => void {
  const source = new EventSource(apiUrl(`/api/jobs/${jobId}/events`));

  source.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data) as DownloadJob;
      onUpdate(data);
      if (data.status === "completed" || data.status === "failed") {
        source.close();
      }
    } catch {
      // Ignore malformed heartbeat lines.
    }
  };

  source.onerror = () => {
    source.close();
    if (onError) onError();
  };

  return () => source.close();
}

export async function getJobStatus(jobId: string): Promise<DownloadJob> {
  const res = await fetch(apiUrl(`/api/jobs/${jobId}`));
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as DownloadJob;
}

export function getJobFileUrl(jobId: string): string {
  return apiUrl(`/api/jobs/${jobId}/file`);
}

export function getProxyImageUrl(imageUrl?: string | null): string {
  if (!imageUrl) return "";
  return apiUrl(`/api/proxy-image?url=${encodeURIComponent(imageUrl)}`);
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(apiUrl("/api/health"));
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as HealthResponse;
}

export function formatBytes(bytes?: number | null): string {
  if (!bytes || bytes <= 0) return "";
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

export function formatDuration(seconds?: number | null): string {
  if (!seconds || seconds <= 0) return "";
  const total = Math.round(seconds);
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${mins}:${String(secs).padStart(2, "0")}`;
}
