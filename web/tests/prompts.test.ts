import assert from "node:assert/strict";
import test from "node:test";
import {
  CATEGORY_CONFIGS,
  KIDS_SHERU_CONFIG,
  OUTPUT_CONTRACT,
  PROMPT_PRESETS,
  buildCommandPrompt,
  buildPromptChain,
  getCategoryConfig,
  getPreset,
  isPromptCommand,
  type PromptCommand,
} from "../lib/prompts";

const EXPECTED: readonly PromptCommand[] = [
  "/idea",
  "/hook",
  "/script",
  "/storyboard",
  "/caption",
];

test("output contract lists the five commands in canonical order", () => {
  assert.deepEqual([...OUTPUT_CONTRACT], EXPECTED);
});

test("every contract command has a preset with non-empty description", () => {
  assert.equal(PROMPT_PRESETS.length, 5);
  for (const command of EXPECTED) {
    const preset = getPreset(command as (typeof EXPECTED)[number]);
    assert.equal(preset.command, command);
    assert.ok(preset.description.trim().length > 0, `${command} must have a description`);
    assert.ok(preset.label.trim().length > 0, `${command} must have a label`);
  }
});

test("presets appear in the same order as the output contract", () => {
  assert.deepEqual(PROMPT_PRESETS.map((preset) => preset.command), EXPECTED);
});

test("isPromptCommand accepts known commands and rejects others", () => {
  for (const command of EXPECTED) assert.equal(isPromptCommand(command), true);
  assert.equal(isPromptCommand("/publish"), false);
  assert.equal(isPromptCommand("idea"), false);
});

test("buildPromptChain emits all five commands in order", () => {
  const chain = buildPromptChain();
  const positions = EXPECTED.map((command) => chain.indexOf(command));
  assert.ok(positions.every((position) => position >= 0), "every command must appear");
  const sorted = [...positions].sort((a, b) => a - b);
  assert.deepEqual(positions, sorted, "commands must appear in contract order");
});

test("buildPromptChain appends continuity context when provided", () => {
  const chain = buildPromptChain("Previous episode: The Signal");
  assert.ok(chain.includes("Previous episode: The Signal"));
  assert.ok(chain.includes("avoid duplicates"));
});

test("buildCommandPrompt targets a single command", () => {
  const prompt = buildCommandPrompt("/hook");
  assert.ok(prompt.includes("/hook"));
  assert.ok(prompt.includes("3-second"));
  assert.ok(!prompt.includes("/storyboard"), "single-command prompt must not include other steps");
});

test("getPreset throws for an unknown command", () => {
  assert.throws(() => getPreset("/publish" as (typeof EXPECTED)[number]), /Unknown prompt command/);
});

test("kids_sheru category config exposes a 5-shorts batch size", () => {
  assert.equal(KIDS_SHERU_CONFIG.id, "kids_sheru");
  assert.equal(KIDS_SHERU_CONFIG.channel, "warstudio-kids-sheru");
  assert.equal(KIDS_SHERU_CONFIG.batchSizePerRun, 5);
  assert.equal(KIDS_SHERU_CONFIG.audience, "kids_family_safe");
  assert.equal(CATEGORY_CONFIGS.length, 1);
  assert.equal(getCategoryConfig("kids_sheru")?.batchSizePerRun, 5);
  assert.equal(getCategoryConfig("horror"), undefined);
});
