import type { HistoryEntry } from "../types/media";

const STORAGE_KEY = "klipbox-history-v1";
const MAX_ENTRIES = 16;

export function loadHistory(): HistoryEntry[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as HistoryEntry[]) : [];
  } catch {
    return [];
  }
}

export function pushHistory(entry: HistoryEntry): HistoryEntry[] {
  const existing = loadHistory().filter((item) => item.url !== entry.url);
  const updated = [entry, ...existing].slice(0, MAX_ENTRIES);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  } catch {
    // Ignore storage quota issues cleanly.
  }
  return updated;
}

export function removeHistoryItem(url: string): HistoryEntry[] {
  const updated = loadHistory().filter((item) => item.url !== url);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  } catch {
    // Ignore storage quota issues cleanly.
  }
  return updated;
}

export function clearHistory(): HistoryEntry[] {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage quota issues cleanly.
  }
  return [];
}
