"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Check,
  Copy,
  Download,
  ExternalLink,
  FolderOpen,
  GitFork,
  Keyboard,
  Search,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { getParametricSpec, getTerminals } from "@/lib/logic/engine";
import { MOUSE_TIPS, SHORTCUT_GROUPS } from "./shortcuts";
import type {
  CircuitNodeData,
  CircuitSummary,
  TruthTableResult,
} from "@/lib/logic/types";

function ModalShell({
  title,
  subtitle,
  onClose,
  maxWidth = "max-w-md",
  children,
}: {
  title: string;
  subtitle?: string;
  onClose: () => void;
  maxWidth?: string;
  children: React.ReactNode;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-[1px]"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={`w-full ${maxWidth} rounded-lg border shadow-xl overflow-hidden flex flex-col max-h-[85vh]`}
        style={{
          background: "var(--bg-surface)",
          borderColor: "var(--border-subtle)",
          color: "var(--text-primary)",
        }}
      >
        <div
          className="flex items-start justify-between gap-3 px-4 py-3 border-b"
          style={{
            background: "var(--bg-chrome)",
            borderColor: "var(--border-subtle)",
          }}
        >
          <div>
            <h2 className="text-sm font-semibold">{title}</h2>
            {subtitle && (
              <p className="text-xs mt-0.5" style={{ color: "var(--text-secondary)" }}>
                {subtitle}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 hover:bg-[var(--bg-hover)]"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-4 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

export function RenameModal({
  currentName,
  kind,
  onSubmit,
  onClose,
}: {
  currentName: string;
  kind: string;
  onSubmit: (name: string) => void;
  onClose: () => void;
}) {
  const [name, setName] = useState(currentName);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    onSubmit(name.trim());
  };

  return (
    <ModalShell title="Rename Component" subtitle={kind} onClose={onClose}>
      <form onSubmit={handleSave} className="space-y-4">
        <div>
          <label className="block text-xs font-medium mb-1.5">Pin / part label</label>
          <input
            autoFocus
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded border px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
        </div>
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded border px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={!name.trim()}
            className="rounded px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-40"
            style={{ background: "var(--text-accent)" }}
          >
            Rename
          </button>
        </div>
      </form>
    </ModalShell>
  );
}

export function SetBitsModal({
  node,
  onSubmit,
  onClose,
}: {
  node: CircuitNodeData;
  onSubmit: (bits: number) => void;
  onClose: () => void;
}) {
  const spec = getParametricSpec(node.kind);
  const [bits, setBits] = useState(node.bits ?? spec?.defaultBits ?? 1);

  if (!spec) return null;
  const previewPins = spec.pins(bits);

  return (
    <ModalShell
      title="Configure Bit Width"
      subtitle={`${node.kind} — ${node.name}`}
      onClose={onClose}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit(bits);
        }}
        className="space-y-4"
      >
        <div className="flex items-center justify-between gap-4">
          <label className="text-xs font-medium">
            {spec.bitsLabel} ({spec.minBits}–{spec.maxBits})
          </label>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setBits((b) => Math.max(spec.minBits, b - 1))}
              className="w-8 h-8 rounded border text-sm font-mono hover:bg-[var(--bg-hover)]"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              −
            </button>
            <input
              type="number"
              min={spec.minBits}
              max={spec.maxBits}
              value={bits}
              onChange={(e) => {
                const v = Number(e.target.value);
                if (Number.isInteger(v) && v >= spec.minBits && v <= spec.maxBits) {
                  setBits(v);
                }
              }}
              className="w-14 h-8 rounded border text-center text-sm font-mono"
              style={{
                background: "var(--bg-canvas)",
                borderColor: "var(--border-subtle)",
              }}
            />
            <button
              type="button"
              onClick={() => setBits((b) => Math.min(spec.maxBits, b + 1))}
              className="w-8 h-8 rounded border text-sm font-mono hover:bg-[var(--bg-hover)]"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              +
            </button>
          </div>
        </div>

        <div
          className="rounded border p-3 text-xs space-y-1.5"
          style={{
            background: "var(--bg-canvas)",
            borderColor: "var(--border-subtle)",
          }}
        >
          <div className="font-medium">
            {spec.describe(bits)} ({previewPins.inputNames.length} in,{" "}
            {previewPins.outputNames.length} out)
          </div>
          <div className="font-mono text-[11px]" style={{ color: "var(--text-secondary)" }}>
            In: {previewPins.inputNames.join(", ")}
          </div>
          <div className="font-mono text-[11px]" style={{ color: "var(--text-secondary)" }}>
            Out: {previewPins.outputNames.join(", ")}
          </div>
        </div>

        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded border px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            Cancel
          </button>
          <button
            type="submit"
            className="rounded px-3.5 py-1.5 text-xs font-medium text-white"
            style={{ background: "var(--text-accent)" }}
          >
            Apply {bits}-bit
          </button>
        </div>
      </form>
    </ModalShell>
  );
}

export function CommentModal({
  initialText = "",
  title,
  onSubmit,
  onClose,
}: {
  initialText?: string;
  title: string;
  onSubmit: (text: string) => void;
  onClose: () => void;
}) {
  const [text, setText] = useState(initialText);

  const save = () => onSubmit(text.trim());

  return (
    <ModalShell title={title} subtitle="Ctrl+Enter to save" onClose={onClose}>
      <div className="space-y-4">
        <textarea
          autoFocus
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
              e.preventDefault();
              save();
            }
          }}
          placeholder="Add schematic annotation or note..."
          className="w-full rounded border p-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
          style={{
            background: "var(--bg-canvas)",
            borderColor: "var(--border-subtle)",
          }}
        />
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded border px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={save}
            className="rounded px-3.5 py-1.5 text-xs font-medium text-white"
            style={{ background: "var(--text-accent)" }}
          >
            Save Note
          </button>
        </div>
      </div>
    </ModalShell>
  );
}

export function CreateGateModal({
  nodes,
  categories,
  saving,
  error,
  onSubmit,
  onClose,
}: {
  nodes: CircuitNodeData[];
  categories: string[];
  saving: boolean;
  error: string | null;
  onSubmit: (name: string, category: string) => void;
  onClose: () => void;
}) {
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Custom");
  const { switches, lamps } = useMemo(() => getTerminals(nodes), [nodes]);

  return (
    <ModalShell
      title="Create Custom IC Gate"
      subtitle="Package the current board as a reusable component in the shared library"
      onClose={onClose}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit(name, category);
        }}
        className="space-y-4"
      >
        <div>
          <label className="block text-xs font-medium mb-1">Component Name</label>
          <input
            autoFocus
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. MY_ADDER, SR_LOGIC"
            className="w-full rounded border px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
        </div>

        <div>
          <label className="block text-xs font-medium mb-1">Category</label>
          <input
            type="text"
            list="gate-categories"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="w-full rounded border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
          <datalist id="gate-categories">
            {Array.from(new Set(["Custom", ...categories])).map((cat) => (
              <option key={cat} value={cat} />
            ))}
          </datalist>
        </div>

        <div
          className="rounded border p-3 text-xs space-y-1.5"
          style={{
            background: "var(--bg-canvas)",
            borderColor: "var(--border-subtle)",
          }}
        >
          <p style={{ color: "var(--text-secondary)" }}>
            SWITCHes become inputs and LAMPs become outputs, ordered top-to-bottom.
          </p>
          <div className="font-mono text-[11px]">
            <span className="font-semibold">Inputs ({switches.length}):</span>{" "}
            {switches.length > 0 ? switches.map((s) => s.name).join(", ") : "None"}
          </div>
          <div className="font-mono text-[11px]">
            <span className="font-semibold">Outputs ({lamps.length}):</span>{" "}
            {lamps.length > 0 ? lamps.map((l) => l.name).join(", ") : "None"}
          </div>
        </div>

        {error && (
          <div
            className="rounded border px-3 py-2 text-xs"
            style={{
              borderColor: "var(--text-err)",
              color: "var(--text-err)",
            }}
          >
            {error}
          </div>
        )}

        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded border px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving || !name.trim() || switches.length === 0 || lamps.length === 0}
            className="rounded px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-40"
            style={{ background: "var(--text-accent)" }}
          >
            {saving ? "Saving..." : "Create Gate"}
          </button>
        </div>
      </form>
    </ModalShell>
  );
}

export function TruthTableModal({
  table,
  activeInputState,
  onClose,
}: {
  table: TruthTableResult;
  activeInputState: boolean[];
  onClose: () => void;
}) {
  const exportCsv = () => {
    const header = [...table.inputNames, ...table.outputNames].join(",");
    const body = table.rows
      .map((r) =>
        [...r.inputs.map((v) => (v ? 1 : 0)), ...r.outputs.map((v) => (v ? 1 : 0))].join(
          ","
        )
      )
      .join("\n");
    const blob = new Blob([`${header}\n${body}\n`], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "truth-table.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <ModalShell
      title="Truth Table"
      subtitle={`${table.rows.length} combinations (${table.inputNames.length} inputs → ${table.outputNames.length} outputs)`}
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      <div className="space-y-3">
        <div className="flex items-center justify-between text-xs">
          <span style={{ color: "var(--text-secondary)" }}>
            Highlighted row matches your current live switch states.
          </span>
          <button
            type="button"
            onClick={exportCsv}
            className="inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </button>
        </div>

        <div
          className="overflow-auto max-h-[55vh] rounded border"
          style={{ borderColor: "var(--border-subtle)" }}
        >
          <table className="w-full text-xs font-mono border-collapse">
            <thead
              className="sticky top-0 z-10"
              style={{ background: "var(--bg-chrome)" }}
            >
              <tr>
                {table.inputNames.map((name, idx) => (
                  <th
                    key={`in-${idx}`}
                    className="px-3 py-2 text-center border-b font-semibold"
                    style={{ borderColor: "var(--border-subtle)" }}
                  >
                    {name}
                  </th>
                ))}
                <th
                  className="w-2 border-b border-x"
                  style={{
                    borderColor: "var(--border-subtle)",
                    background: "var(--bg-surface)",
                  }}
                />
                {table.outputNames.map((name, idx) => (
                  <th
                    key={`out-${idx}`}
                    className="px-3 py-2 text-center border-b font-semibold"
                    style={{
                      borderColor: "var(--border-subtle)",
                      color: "var(--text-accent)",
                    }}
                  >
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, rIdx) => {
                const isCurrent =
                  activeInputState.length === row.inputs.length &&
                  row.inputs.every((v, i) => v === activeInputState[i]);
                return (
                  <tr
                    key={rIdx}
                    style={{
                      background: isCurrent
                        ? "var(--bg-active)"
                        : rIdx % 2 === 1
                        ? "var(--bg-chrome)"
                        : "transparent",
                    }}
                  >
                    {row.inputs.map((v, i) => (
                      <td
                        key={`iv-${i}`}
                        className="px-3 py-1.5 text-center border-b tabular-nums"
                        style={{
                          borderColor: "var(--border-subtle)",
                          color: v ? "var(--text-ok)" : "var(--text-secondary)",
                          fontWeight: v ? 600 : 400,
                        }}
                      >
                        {v ? "1" : "0"}
                      </td>
                    ))}
                    <td
                      className="border-b border-x"
                      style={{ borderColor: "var(--border-subtle)" }}
                    />
                    {row.outputs.map((v, i) => (
                      <td
                        key={`ov-${i}`}
                        className="px-3 py-1.5 text-center border-b tabular-nums"
                        style={{
                          borderColor: "var(--border-subtle)",
                          color: v ? "var(--text-ok)" : "var(--text-secondary)",
                          fontWeight: v ? 700 : 400,
                        }}
                      >
                        {v ? "1" : "0"}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </ModalShell>
  );
}

export function SaveShareModal({
  circuitId,
  isTemplate,
  initialTitle,
  initialDescription,
  saving,
  error,
  onSave,
  onClose,
}: {
  circuitId: string | null;
  isTemplate: boolean;
  initialTitle: string;
  initialDescription: string;
  saving: boolean;
  error: string | null;
  onSave: (title: string, description: string, asNew: boolean) => Promise<string | null>;
  onClose: () => void;
}) {
  const [title, setTitle] = useState(initialTitle);
  const [description, setDescription] = useState(initialDescription);
  const [savedId, setSavedId] = useState<string | null>(circuitId);
  const [copied, setCopied] = useState(false);

  const shareUrl =
    savedId && typeof window !== "undefined"
      ? `${window.location.origin}/c/${savedId}`
      : null;

  const handleSave = async (asNew: boolean) => {
    const id = await onSave(title, description, asNew);
    if (id) setSavedId(id);
  };

  const copyLink = async () => {
    if (!shareUrl) return;
    await navigator.clipboard.writeText(shareUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <ModalShell
      title="Save & Share Circuit"
      subtitle="No account or signup required — saved circuits get an instant shareable link"
      onClose={onClose}
    >
      <div className="space-y-4">
        <div>
          <label className="block text-xs font-medium mb-1">Circuit Title</label>
          <input
            autoFocus
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. 4-Bit Ripple Adder"
            className="w-full rounded border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
        </div>

        <div>
          <label className="block text-xs font-medium mb-1">
            Description (optional)
          </label>
          <textarea
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Brief note about what this circuit does..."
            className="w-full rounded border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
        </div>

        {shareUrl && (
          <div
            className="rounded border p-3 space-y-1.5"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          >
            <div className="text-xs font-medium">Shareable Link</div>
            <div className="flex items-center gap-2">
              <input
                readOnly
                value={shareUrl}
                className="flex-1 rounded border px-2.5 py-1.5 text-xs font-mono"
                style={{
                  background: "var(--bg-surface)",
                  borderColor: "var(--border-subtle)",
                }}
              />
              <button
                type="button"
                onClick={copyLink}
                className="inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
                style={{ borderColor: "var(--border-subtle)" }}
              >
                {copied ? (
                  <>
                    <Check className="w-3.5 h-3.5 text-emerald-500" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {error && (
          <div
            className="rounded border px-3 py-2 text-xs"
            style={{ borderColor: "var(--text-err)", color: "var(--text-err)" }}
          >
            {error}
          </div>
        )}

        <div className="flex flex-wrap justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded border px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            Close
          </button>
          {circuitId && !isTemplate && (
            <button
              type="button"
              disabled={saving}
              onClick={() => handleSave(true)}
              className="inline-flex items-center gap-1.5 rounded border px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)] disabled:opacity-40"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              <GitFork className="w-3.5 h-3.5" />
              Save as Fork
            </button>
          )}
          <button
            type="button"
            disabled={saving}
            onClick={() => handleSave(!circuitId || isTemplate)}
            className="rounded px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-40"
            style={{ background: "var(--text-accent)" }}
          >
            {saving
              ? "Saving..."
              : circuitId && !isTemplate
              ? "Update Saved Circuit"
              : "Save & Get Link"}
          </button>
        </div>
      </div>
    </ModalShell>
  );
}

export function CircuitsBrowserModal({
  currentCircuitId,
  onSelectCircuit,
  onDeleteCircuit,
  onClose,
}: {
  currentCircuitId: string | null;
  onSelectCircuit: (id: string) => void;
  onDeleteCircuit: (id: string) => Promise<void>;
  onClose: () => void;
}) {
  const [circuits, setCircuits] = useState<CircuitSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/circuits")
      .then((res) => res.json() as Promise<{ circuits?: CircuitSummary[] }>)
      .then((data) => {
        if (!cancelled) {
          setCircuits(data.circuits ?? []);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return circuits;
    return circuits.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        c.description.toLowerCase().includes(q) ||
        c.id.toLowerCase().includes(q)
    );
  }, [circuits, query]);

  const savedCircuits = filtered.filter((c) => !c.isTemplate);
  const templates = filtered.filter((c) => c.isTemplate);

  const copyShare = async (id: string) => {
    const url = `${window.location.origin}/c/${id}`;
    await navigator.clipboard.writeText(url);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const handleDelete = async (id: string) => {
    await onDeleteCircuit(id);
    setCircuits((prev) => prev.filter((c) => c.id !== id));
  };

  const renderItem = (c: CircuitSummary) => {
    const isActive = c.id === currentCircuitId;
    return (
      <div
        key={c.id}
        className="flex items-start justify-between gap-3 rounded border p-3 transition-colors"
        style={{
          borderColor: isActive ? "var(--text-accent)" : "var(--border-subtle)",
          background: isActive ? "var(--bg-active)" : "var(--bg-canvas)",
        }}
      >
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold truncate">{c.title}</span>
            <span
              className="rounded px-1.5 py-0.5 text-[10px] font-mono"
              style={{
                background: "var(--bg-chrome)",
                color: "var(--text-secondary)",
              }}
            >
              {c.nodeCount} parts
            </span>
          </div>
          {c.description && (
            <p
              className="text-xs mt-1 line-clamp-2"
              style={{ color: "var(--text-secondary)" }}
            >
              {c.description}
            </p>
          )}
          <div
            className="text-[11px] font-mono mt-1.5"
            style={{ color: "var(--text-secondary)" }}
          >
            /c/{c.id} · Updated {new Date(c.updatedAt).toLocaleString()}
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={() => onSelectCircuit(c.id)}
            className="inline-flex items-center gap-1 rounded px-2.5 py-1.5 text-xs font-medium text-white"
            style={{ background: "var(--text-accent)" }}
          >
            <ExternalLink className="w-3.5 h-3.5" />
            Open
          </button>
          <button
            type="button"
            onClick={() => copyShare(c.id)}
            className="rounded border p-1.5 hover:bg-[var(--bg-hover)]"
            style={{ borderColor: "var(--border-subtle)" }}
            title="Copy share link"
          >
            {copiedId === c.id ? (
              <Check className="w-3.5 h-3.5 text-emerald-500" />
            ) : (
              <Copy className="w-3.5 h-3.5" />
            )}
          </button>
          {!c.isTemplate && (
            <button
              type="button"
              onClick={() => handleDelete(c.id)}
              className="rounded border p-1.5 hover:bg-[var(--bg-danger-active)]"
              style={{
                borderColor: "var(--border-subtle)",
                color: "var(--text-err)",
              }}
              title="Delete saved circuit"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <ModalShell
      title="Circuits & Starter Templates"
      subtitle="Open any saved circuit or interactive template — all stored locally in SQLite with instant share links"
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      <div className="space-y-4">
        <div className="relative">
          <Search
            className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2"
            style={{ color: "var(--text-secondary)" }}
          />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter circuits by title, description, or ID..."
            className="w-full rounded border pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
        </div>

        {loading ? (
          <div className="py-8 text-center text-xs" style={{ color: "var(--text-secondary)" }}>
            Loading saved circuits...
          </div>
        ) : (
          <div className="space-y-5">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold mb-2">
                <FolderOpen className="w-3.5 h-3.5" />
                Saved Circuits ({savedCircuits.length})
              </div>
              {savedCircuits.length === 0 ? (
                <div
                  className="rounded border border-dashed p-4 text-center text-xs"
                  style={{
                    borderColor: "var(--border-subtle)",
                    color: "var(--text-secondary)",
                  }}
                >
                  No saved circuits yet. Click Save & Share on the toolbar to persist your
                  current design.
                </div>
              ) : (
                <div className="space-y-2">{savedCircuits.map(renderItem)}</div>
              )}
            </div>

            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold mb-2">
                <Sparkles className="w-3.5 h-3.5" />
                Starter Templates ({templates.length})
              </div>
              <div className="space-y-2">{templates.map(renderItem)}</div>
            </div>
          </div>
        )}
      </div>
    </ModalShell>
  );
}


export function ShortcutsGuideModal({ onClose }: { onClose: () => void }) {
  const [query, setQuery] = useState("");

  const filteredGroups = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return SHORTCUT_GROUPS;
    return SHORTCUT_GROUPS.map((group) => ({
      ...group,
      items: group.items.filter(
        (item) =>
          item.description.toLowerCase().includes(q) ||
          (item.note?.toLowerCase().includes(q) ?? false) ||
          item.keys.some((k) => k.toLowerCase().includes(q)) ||
          group.title.toLowerCase().includes(q)
      ),
    })).filter((g) => g.items.length > 0);
  }, [query]);

  return (
    <ModalShell
      title="Keyboard Shortcuts & Controls Guide"
      subtitle="Press ? anytime to toggle this guide · Ctrl shortcuts work with Cmd on macOS"
      onClose={onClose}
      maxWidth="max-w-3xl"
    >
      <div className="space-y-4">
        <div className="relative">
          <Search
            className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2"
            style={{ color: "var(--text-secondary)" }}
          />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search shortcuts, keys, or actions (e.g. wire, undo, zoom, XOR)..."
            className="w-full rounded border pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--text-accent)]"
            style={{
              background: "var(--bg-canvas)",
              borderColor: "var(--border-subtle)",
            }}
          />
        </div>

        {filteredGroups.length === 0 ? (
          <div
            className="rounded border border-dashed py-8 text-center text-xs"
            style={{
              borderColor: "var(--border-subtle)",
              color: "var(--text-secondary)",
            }}
          >
            No shortcuts match &ldquo;{query}&rdquo;.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
            {filteredGroups.map((group) => (
              <section
                key={group.id}
                className="rounded border overflow-hidden"
                style={{
                  borderColor: "var(--border-subtle)",
                  background: "var(--bg-canvas)",
                }}
              >
                <div
                  className="px-3 py-2 border-b flex items-center gap-1.5 text-xs font-semibold"
                  style={{
                    background: "var(--bg-chrome)",
                    borderColor: "var(--border-subtle)",
                  }}
                >
                  <Keyboard className="w-3.5 h-3.5" style={{ color: "var(--text-accent)" }} />
                  <span>{group.title}</span>
                </div>
                <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
                  {group.items.map((item, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between gap-3 px-3 py-1.5 text-xs"
                      style={{ borderColor: "var(--border-subtle)" }}
                    >
                      <div className="min-w-0">
                        <span>{item.description}</span>
                        {item.note && (
                          <span
                            className="ml-1.5 text-[11px]"
                            style={{ color: "var(--text-secondary)" }}
                          >
                            ({item.note})
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        {item.keys.map((k, kIdx) => (
                          <React.Fragment key={kIdx}>
                            {kIdx > 0 && item.keys.length <= 2 && (
                              <span
                                className="text-[10px]"
                                style={{ color: "var(--text-secondary)" }}
                              >
                                +
                              </span>
                            )}
                            <kbd
                              className="inline-flex items-center justify-center min-w-[22px] h-5 px-1.5 rounded border text-[11px] font-mono font-semibold"
                              style={{
                                background: "var(--bg-surface)",
                                borderColor: "var(--border-strong)",
                                color: "var(--text-primary)",
                                boxShadow: "0 1px 0 var(--border-subtle)",
                              }}
                            >
                              {k}
                            </kbd>
                          </React.Fragment>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}

        {/* Mouse & Wiring Gestures */}
        <section
          className="rounded border overflow-hidden"
          style={{
            borderColor: "var(--border-subtle)",
            background: "var(--bg-canvas)",
          }}
        >
          <div
            className="px-3 py-2 border-b text-xs font-semibold"
            style={{
              background: "var(--bg-chrome)",
              borderColor: "var(--border-subtle)",
            }}
          >
            Mouse &amp; Wiring Gestures
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1.5 p-3 text-xs">
            {MOUSE_TIPS.map((tip, idx) => (
              <div key={idx} className="flex flex-col">
                <span className="font-mono text-[11px] font-semibold" style={{ color: "var(--text-accent)" }}>
                  {tip.gesture}
                </span>
                <span style={{ color: "var(--text-secondary)" }}>{tip.action}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </ModalShell>
  );
}
