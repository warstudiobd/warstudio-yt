"use client";

import { Fragment, useCallback, useMemo, useState } from "react";
import { cn } from "@/lib/cn";
import {
  KIDS_SHERU_CONFIG,
  OUTPUT_CONTRACT,
  PROMPT_LANGUAGE,
  PROMPT_MODE,
  PROMPT_PRESETS,
  buildPromptChain,
  type PromptCommand,
} from "@/lib/prompts";
import { CheckIcon, CopyIcon, SparkleIcon } from "./icons";

async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* clipboard unavailable — fall through to the legacy path */
  }
  try {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

export function PromptStudio() {
  const [selected, setSelected] = useState<PromptCommand>("/idea");
  const [copied, setCopied] = useState<string | null>(null);

  const chain = useMemo(() => buildPromptChain(), []);
  const selectedPreset = useMemo(
    () => PROMPT_PRESETS.find((preset) => preset.command === selected) ?? PROMPT_PRESETS[0],
    [selected],
  );

  const copy = useCallback(async (text: string, key: string) => {
    const ok = await copyText(text);
    if (!ok) return;
    setCopied(key);
    window.setTimeout(() => setCopied((current) => (current === key ? null : current)), 1600);
  }, []);

  return (
    <section className="content-section prompt-studio" id="prompts">
      <div className="section-heading">
        <div>
          <span className="section-kicker">03 / AI PROMPT STUDIO</span>
          <h2>অটো-জেনারেটেড গল্পের ফরম্যাট</h2>
          <p>
            প্রতিটি গল্প এই ক্রমে AI দিয়ে তৈরি হয় — আইডিয়া → হুক → স্ক্রিপ্ট → স্টোরিবোর্ড →
            ক্যাপশন। প্রিসেট ক্লিক করে প্রম্পট দেখুন বা পুরো চেইন কপি করুন।
          </p>
        </div>
        <div className="prompt-header-actions">
          <span
            className="batch-badge"
            title={`${KIDS_SHERU_CONFIG.channel} · ${KIDS_SHERU_CONFIG.audience} · ${KIDS_SHERU_CONFIG.aspectRatio} · ${KIDS_SHERU_CONFIG.durationSecRange[0]}-${KIDS_SHERU_CONFIG.durationSecRange[1]}s`}
          >
            <span className="batch-badge-label">{KIDS_SHERU_CONFIG.label}</span>
            <strong>{KIDS_SHERU_CONFIG.batchSizePerRun}</strong>
            <span className="batch-badge-unit">shorts / run</span>
          </span>
          <button className="button button-ghost button-small" type="button" onClick={() => void copy(chain, "chain")}>
            {copied === "chain" ? <CheckIcon /> : <CopyIcon />}
            {copied === "chain" ? "Copied chain" : "Copy full chain"}
          </button>
        </div>
      </div>

      <div className="prompt-flow" role="list" aria-label="Prompt output contract order">
        {OUTPUT_CONTRACT.map((command, index) => {
          const preset = PROMPT_PRESETS.find((entry) => entry.command === command) ?? PROMPT_PRESETS[0];
          return (
            <Fragment key={command}>
              <div className="prompt-flow-step" role="listitem">
                <span className="prompt-flow-number">{String(index + 1).padStart(2, "0")}</span>
                <code className="prompt-flow-command">{preset.command}</code>
                <span className="prompt-flow-label">{preset.label}</span>
              </div>
              {index < OUTPUT_CONTRACT.length - 1 ? (
                <span className="prompt-flow-arrow" aria-hidden>→</span>
              ) : null}
            </Fragment>
          );
        })}
      </div>

      <div className="prompt-grid">
        {PROMPT_PRESETS.map((preset) => (
          <button
            className={cn("prompt-card", selected === preset.command && "prompt-card-active")}
            type="button"
            key={preset.command}
            onClick={() => setSelected(preset.command)}
            aria-pressed={selected === preset.command}
          >
            <span className="prompt-card-top">
              <span className="prompt-card-command">{preset.command}</span>
              <span className="prompt-card-output">{preset.output}</span>
            </span>
            <strong className="prompt-card-label">{preset.label}</strong>
            <span className="prompt-card-desc">{preset.description}</span>
          </button>
        ))}
      </div>

      <div className="prompt-detail">
        <div className="prompt-detail-header">
          <div>
            <span className="eyebrow">Selected preset</span>
            <h3>
              <SparkleIcon className="prompt-detail-spark" />
              <code>{selectedPreset.command}</code> {selectedPreset.label}
            </h3>
          </div>
          <button
            className="button button-ghost button-small"
            type="button"
            onClick={() => void copy(selectedPreset.description, selectedPreset.command)}
          >
            {copied === selectedPreset.command ? <CheckIcon /> : <CopyIcon />}
            {copied === selectedPreset.command ? "Copied" : "Copy prompt"}
          </button>
        </div>
        <pre className="prompt-detail-text">{selectedPreset.description}</pre>
        <p className="prompt-detail-meta">
          Mode <code>{PROMPT_MODE}</code> · Language <code>{PROMPT_LANGUAGE}</code> · Contract order{" "}
          {OUTPUT_CONTRACT.join(" → ")}
        </p>
      </div>
    </section>
  );
}
