import assert from "node:assert/strict";
import test from "node:test";
import {
  filterTeamMembers,
  getInitials,
  safeAvatarUrl,
  sortTeamMembers,
  type TeamMember,
  type TeamStatus,
} from "../lib/team";

function member(overrides: Partial<TeamMember> = {}): TeamMember {
  return {
    id: "00000000-0000-4000-8000-000000000001",
    name: "Rakib Hasan",
    role: "Director",
    email: "rakib@example.com",
    avatar_url: null,
    status: "active",
    created_at: "2026-01-01T00:00:00.000Z",
    ...overrides,
  };
}

test("getInitials returns two-letter initials", () => {
  assert.equal(getInitials("Rakib Hasan"), "RH");
  assert.equal(getInitials("Solo"), "SO");
  assert.equal(getInitials("  "), "?");
  assert.equal(getInitials("Mary Jane Watson"), "MW");
});

test("sortTeamMembers orders active, away, offline then alphabetically", () => {
  const rows = [
    member({ name: "Zed", status: "offline" }),
    member({ name: "Amy", status: "active" }),
    member({ name: "Bob", status: "active" }),
    member({ name: "Cal", status: "away" }),
  ];
  const sorted = sortTeamMembers(rows).map((row) => row.name);
  assert.deepEqual(sorted, ["Amy", "Bob", "Cal", "Zed"]);
});

test("filterTeamMembers filters by status and searches name, role, email", () => {
  const rows = [
    member(),
    member({ id: "2", name: "Maya Akter", role: "Scriptwriter", email: "maya@example.com", status: "away" }),
  ];
  assert.equal(filterTeamMembers(rows, "all", "maya").length, 1);
  assert.equal(filterTeamMembers(rows, "active", "").length, 1);
  assert.equal(filterTeamMembers(rows, "away", "").length, 1);
  assert.equal(filterTeamMembers(rows, "all", "scriptwriter").length, 1);
  assert.equal(filterTeamMembers(rows, "all", "rakib@example.com").length, 1);
  assert.equal(filterTeamMembers(rows, "offline", "").length, 0);
});

test("safeAvatarUrl only allows http(s) URLs", () => {
  assert.equal(safeAvatarUrl("javascript:alert(1)"), null);
  assert.equal(safeAvatarUrl("https://example.com/a.png"), "https://example.com/a.png");
  assert.equal(safeAvatarUrl("http://example.com/a.png"), "http://example.com/a.png");
  assert.equal(safeAvatarUrl(null), null);
  assert.equal(safeAvatarUrl("not-a-url"), null);
});

test("TeamStatus union covers the three expected values", () => {
  const statuses: TeamStatus[] = ["active", "away", "offline"];
  for (const status of statuses) assert.equal(typeof status, "string");
});
