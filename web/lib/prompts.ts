/**
 * Warstudio YT viral-pipeline prompt presets.
 *
 * This module mirrors the canonical contract at
 * `prompts/viral_pipeline_commands.json` (repository root). The dashboard and
 * the Python prompt helper both rely on the same five commands in the same
 * order so every story is auto-generated through one consistent format:
 * /idea → /hook → /script → /storyboard → /caption.
 *
 * `run_daily.py` and `.github/workflows/*` are intentionally not touched by
 * this preset layer.
 */

export type PromptCommand = "/idea" | "/hook" | "/script" | "/storyboard" | "/caption";

export interface PromptPreset {
  command: PromptCommand;
  label: string;
  description: string;
  output: string;
}

export const PROMPT_CHANNEL = "warstudio-yt";
export const PROMPT_MODE = "auto_ai_generation";
export const PROMPT_LANGUAGE = "bn";

/** Canonical generation order. Keep in sync with output_contract in the JSON. */
export const OUTPUT_CONTRACT: readonly PromptCommand[] = [
  "/idea",
  "/hook",
  "/script",
  "/storyboard",
  "/caption",
] as const;

/**
 * The five presets. Descriptions are copied verbatim from the canonical
 * `prompts/viral_pipeline_commands.json` so the dashboard and the helper stay
 * aligned with the source of truth.
 */
export const PROMPT_PRESETS: readonly PromptPreset[] = [
  {
    command: "/idea",
    label: "Idea",
    description:
      "Generate 1 original Bangla psychological thriller / horror short concept with a twist.",
    output: "1 original concept",
  },
  {
    command: "/hook",
    label: "Hook",
    description: "Write a 3-second spoken + on-screen hook that creates immediate curiosity.",
    output: "3s spoken + on-screen hook",
  },
  {
    command: "/script",
    label: "Script",
    description:
      "Write a 45-50s voiceover script with build-up, tension, twist, and loop ending.",
    output: "45-50s voiceover script",
  },
  {
    command: "/storyboard",
    label: "Storyboard",
    description:
      "Create a scene-by-scene table/list with timestamp, visual prompt, SFX, and on-screen text.",
    output: "scene-by-scene storyboard",
  },
  {
    command: "/caption",
    label: "Caption",
    description: "Write a short engaging caption + relevant Bangla/English horror hashtags.",
    output: "caption + hashtags",
  },
] as const;

export function isPromptCommand(value: string): value is PromptCommand {
  return (OUTPUT_CONTRACT as readonly string[]).includes(value);
}

/**
 * Category-specific generation config. Mirrors the per-category JSON files in
 * `prompts/` (e.g. `prompts/kids_sheru_shorts.json`) so the dashboard can show
 * the batch size and audience without duplicating the canonical contract.
 */
export interface CategoryConfig {
  id: string;
  channel: string;
  label: string;
  audience: string;
  batchSizePerRun: number;
  aspectRatio: string;
  durationSecRange: readonly [number, number];
}

/** Family-safe Sheru Bhai kids shorts channel (prompts/kids_sheru_shorts.json). */
export const KIDS_SHERU_CONFIG: CategoryConfig = {
  id: "kids_sheru",
  channel: "warstudio-kids-sheru",
  label: "Kids Sheru",
  audience: "kids_family_safe",
  batchSizePerRun: 5,
  aspectRatio: "9:16",
  durationSecRange: [25, 45],
};

export const CATEGORY_CONFIGS: readonly CategoryConfig[] = [KIDS_SHERU_CONFIG] as const;

export function getCategoryConfig(id: string): CategoryConfig | undefined {
  return CATEGORY_CONFIGS.find((entry) => entry.id === id);
}

export function getPreset(command: PromptCommand): PromptPreset {
  const preset = PROMPT_PRESETS.find((entry) => entry.command === command);
  if (!preset) throw new Error(`Unknown prompt command: ${command}`);
  return preset;
}

/**
 * Build the full ordered prompt chain that auto-generates a story through all
 * five presets. An optional `context` string carries continuity from a previous
 * episode (e.g. the last title) so new ideas avoid duplicating old ones.
 */
export function buildPromptChain(context = ""): string {
  const lines: string[] = [
    `You are the Warstudio YT viral pipeline generator (mode: ${PROMPT_MODE}, language: ${PROMPT_LANGUAGE}).`,
    "Produce the following five deliverables IN ORDER. Do not skip any step.",
    "",
  ];
  for (const command of OUTPUT_CONTRACT) {
    const preset = getPreset(command);
    lines.push(`${preset.command} — ${preset.label}`);
    lines.push(preset.description);
    lines.push("");
  }
  const trimmedContext = context.trim();
  if (trimmedContext) {
    lines.push("Context from previous episode (keep continuity, avoid duplicates):");
    lines.push(trimmedContext);
    lines.push("");
  }
  lines.push("Return the five sections clearly separated by their command headers.");
  return lines.join("\n");
}

/** Build a single-command prompt, optionally prefixed with continuity context. */
export function buildCommandPrompt(command: PromptCommand, context = ""): string {
  const preset = getPreset(command);
  const lines = [
    `You are the Warstudio YT viral pipeline generator (mode: ${PROMPT_MODE}, language: ${PROMPT_LANGUAGE}).`,
    `Run the ${preset.command} step (${preset.label}).`,
    preset.description,
  ];
  const trimmedContext = context.trim();
  if (trimmedContext) {
    lines.push("", "Context from previous episode (keep continuity, avoid duplicates):", trimmedContext);
  }
  return lines.join("\n");
}
