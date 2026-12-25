import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import type { Platform, VideoStatus } from "./videos";

export type VideoRow = {
  id: string;
  episode_number: number;
  title: string;
  platform: Platform;
  status: VideoStatus;
  external_id: string | null;
  video_url: string | null;
  duration_sec: number | null;
  error_message: string | null;
  created_at: string;
};

export type Database = {
  public: {
    Tables: {
      videos: {
        Row: VideoRow;
        Insert: Omit<VideoRow, "id" | "created_at"> & {
          id?: string;
          created_at?: string;
        };
        Update: Partial<Omit<VideoRow, "id" | "created_at">>;
        Relationships: [];
      };
    };
    Views: Record<string, never>;
    Functions: Record<string, never>;
    Enums: Record<string, never>;
    CompositeTypes: Record<string, never>;
  };
};

const url = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim();
const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY?.trim();

export const SUPABASE_CONFIG_ERROR =
  !url || !anonKey
    ? "Supabase is not configured. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY, then restart the app."
    : null;

export const supabase: SupabaseClient<Database> | null = (() => {
  if (SUPABASE_CONFIG_ERROR || !url || !anonKey) return null;
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;
    return createClient<Database>(url, anonKey, {
      auth: { persistSession: false, autoRefreshToken: false },
    });
  } catch {
    return null;
  }
})();

export const SUPABASE_CLIENT_ERROR =
  SUPABASE_CONFIG_ERROR ??
  (supabase ? null : "The Supabase URL is invalid. Use an http(s) project URL.");
