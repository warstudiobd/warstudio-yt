import { NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";

/**
 * Keep-alive ping for the free-tier Supabase project.
 *
 * Free Supabase projects pause after ~1 week of inactivity; the first query
 * after a pause can take 30-60s to resume the database, which makes the
 * dashboard appear stuck on its loading state. A daily Vercel cron hits this
 * route so the database stays warm.
 *
 * It performs a single harmless read (RLS-protected, anon key only) and never
 * writes. If CRON_SECRET is configured, only Vercel's cron requests are
 * accepted.
 */
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const cronSecret = process.env.CRON_SECRET?.trim();
  if (cronSecret) {
    const auth = request.headers.get("authorization");
    if (auth !== `Bearer ${cronSecret}`) {
      return NextResponse.json({ ok: false, reason: "unauthorized" }, { status: 401 });
    }
  }

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim();
  const key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY?.trim();
  if (!url || !key) {
    return NextResponse.json({ ok: false, reason: "Supabase is not configured" });
  }

  try {
    const supabase = createClient(url, key, {
      auth: { persistSession: false, autoRefreshToken: false },
    });
    const { error } = await supabase.from("videos").select("id").limit(1);
    return NextResponse.json({ ok: !error, at: new Date().toISOString() });
  } catch {
    return NextResponse.json({ ok: false });
  }
}
