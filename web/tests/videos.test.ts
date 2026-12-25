import assert from "node:assert/strict";
import test from "node:test";
import {
  filterVideos,
  findDuplicateGroups,
  formatDuration,
  getLatestVideo,
  normalizeTitle,
  safeExternalUrl,
  videoCategory,
  type Video,
} from "../lib/videos";

function video(overrides: Partial<Video> = {}): Video {
  return {
    id: "00000000-0000-4000-8000-000000000001",
    episode_number: 1,
    title: "The Signal",
    platform: "youtube",
    status: "published",
    external_id: "yt-1",
    video_url: "https://example.com/watch?v=1",
    duration_sec: 125,
    error_message: null,
    created_at: "2026-01-01T00:00:00.000Z",
    ...overrides,
  };
}

test("formatDuration handles hours, minutes, and missing values", () => {
  assert.equal(formatDuration(125), "2:05");
  assert.equal(formatDuration(3661), "1:01:01");
  assert.equal(formatDuration(null), "—");
  assert.equal(formatDuration(-1), "—");
});

test("normalizes titles for duplicate detection", () => {
  assert.equal(normalizeTitle("  The   SIGNAL  "), "the signal");
  assert.equal(normalizeTitle("The　Signal"), "the signal");
});

test("detects duplicate episode numbers and normalized titles", () => {
  const rows = [
    video(),
    video({ id: "00000000-0000-4000-8000-000000000002", platform: "facebook", title: " the   signal " }),
    video({ id: "00000000-0000-4000-8000-000000000003", episode_number: 2, title: "Another Story" }),
  ];
  const groups = findDuplicateGroups(rows);
  assert.equal(groups.length, 2);
  assert.deepEqual(groups.map((group) => group.kind).sort(), ["episode", "title"]);
});

test("filters by status and searches title, number, and external id", () => {
  const rows = [video(), video({ id: "2", episode_number: 2, title: "Night Shift", status: "failed", external_id: "fb-2" })];
  assert.equal(filterVideos(rows, "all", "night").length, 1);
  assert.equal(filterVideos(rows, "published", "").length, 1);
  assert.equal(filterVideos(rows, "all", "fb-2").length, 1);
  assert.equal(filterVideos(rows, "all", "2").length, 1);
});

test("filters by category and defaults legacy rows to horror", () => {
  const rows = [
    video(),
    video({ id: "2", episode_number: 2, title: "Sheru and the Lost Ball", category: "kids_sheru" }),
  ];
  assert.equal(filterVideos(rows, "all", "", "all").length, 2);
  assert.equal(filterVideos(rows, "all", "", "kids_sheru").length, 1);
  assert.equal(filterVideos(rows, "all", "", "horror").length, 1);
  // category label is searchable as well
  assert.equal(filterVideos(rows, "all", "kids sheru").length, 1);
});

test("videoCategory falls back to horror for legacy or unknown values", () => {
  assert.equal(videoCategory({}), "horror");
  assert.equal(videoCategory({ category: null }), "horror");
  assert.equal(videoCategory({ category: "kids_sheru" }), "kids_sheru");
  assert.equal(videoCategory({ category: "something-else" }), "horror");
});

test("selects the highest episode and only allows http(s) video links", () => {
  const rows = [video(), video({ id: "2", episode_number: 3, created_at: "2025-01-01T00:00:00.000Z" })];
  assert.equal(getLatestVideo(rows)?.episode_number, 3);
  assert.equal(safeExternalUrl("javascript:alert(1)"), null);
  assert.equal(safeExternalUrl("https://example.com/video"), "https://example.com/video");
  assert.equal(safeExternalUrl(null), null);
});
