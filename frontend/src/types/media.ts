export type Platform = "tiktok" | "youtube" | "facebook" | "x" | "instagram";

export type MediaType = "video" | "photo" | "audio";

export type JobStatus = "queued" | "downloading" | "processing" | "completed" | "failed";

export interface MediaFormat {
  format_id: string;
  label: string;
  ext: string;
  resolution?: string | null;
  filesize_bytes?: number | null;
  has_video: boolean;
  has_audio: boolean;
  is_audio_only: boolean;
}

export interface MediaItem {
  index: number;
  type: MediaType;
  title?: string | null;
  thumbnail_url?: string | null;
  direct_url?: string | null;
  ext: string;
  width?: number | null;
  height?: number | null;
  duration_sec?: number | null;
  formats: MediaFormat[];
}

export interface AnalyzeResponse {
  analysis_id: string;
  platform: Platform;
  original_url: string;
  resolved_url: string;
  title: string;
  author?: string | null;
  author_avatar?: string | null;
  caption?: string | null;
  thumbnail_url?: string | null;
  items: MediaItem[];
  warnings: string[];
  source_engine: string;
}

export interface DownloadRequest {
  analysis_id: string;
  item_indices?: number[];
  format_id?: string | null;
  audio_only?: boolean;
  as_zip?: boolean;
}

export interface DownloadJob {
  job_id: string;
  status: JobStatus;
  progress: number;
  speed?: string | null;
  eta?: string | null;
  filename?: string | null;
  filesize_bytes?: number | null;
  error?: string | null;
  created_at: string;
}

export interface HealthResponse {
  status: string;
  ffmpeg: boolean;
  yt_dlp: boolean;
  gallery_dl: boolean;
  platforms: Platform[];
}

export interface HistoryEntry {
  url: string;
  platform: Platform;
  title: string;
  author?: string | null;
  itemCount: number;
  analyzedAt: string;
}
