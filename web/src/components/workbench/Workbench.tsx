"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Cpu,
  Download,
  FilePlus,
  FolderOpen,
  Grid,
  Hand,
  Keyboard,
  Maximize2,
  MessageSquarePlus,
  Moon,
  MousePointer2,
  Pen,
  Pencil,
  Redo2,
  Scissors,
  Share2,
  SlidersHorizontal,
  Sun,
  Table2,
  Trash2,
  Undo2,
  Upload,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  canConnect,
  computeTruthTable,
  createNode,
  evaluateCircuit,
  getLibraryCategories,
  getNodePinInfo,
  getTerminals,
  isParametricKind,
  mergeLibraries,
  normalizeCircuit,
  setNodeBits,
} from "@/lib/logic/engine";
import {
  GRID_SIZE,
  MAX_ZOOM,
  MIN_ZOOM,
  nodeSize,
  PEN_COLORS,
} from "@/lib/logic/geometry";
import {
  BUILTIN_KINDS,
  type CircuitNodeData,
  type CircuitRecord,
  type CommentData,
  type ComponentLibrary,
  type CustomGateDefinition,
  type SerializedCircuit,
  type StrokeData,
  type TruthTableResult,
} from "@/lib/logic/types";
import {
  CircuitsBrowserModal,
  CommentModal,
  CreateGateModal,
  RenameModal,
  SaveShareModal,
  SetBitsModal,
  ShortcutsGuideModal,
  TruthTableModal,
} from "./Dialogs";
import { PartPreviewIcon } from "./PartPreviewIcon";
import { SchematicCanvas, type WorkbenchTool } from "./SchematicCanvas";
import { QUICK_PLACE_KEYS } from "./shortcuts";

const QUICK_KEY_BY_KIND: Record<string, string> = Object.fromEntries(
  Object.entries(QUICK_PLACE_KEYS).map(([key, kind]) => [kind, key])
);

interface BoardSnapshot {
  nodes: CircuitNodeData[];
  wirePaths: Record<string, [number, number][]>;
  strokes: StrokeData[];
  comments: CommentData[];
}

interface WorkbenchProps {
  initialCircuit: CircuitRecord | null;
  initialLibrary: ComponentLibrary;
}

function cloneSnapshot(snap: BoardSnapshot): BoardSnapshot {
  return {
    nodes: snap.nodes.map((n) => ({
      ...n,
      inputs: n.inputs.map((r) => (r ? ([r[0], r[1]] as [number, number]) : null)),
    })),
    wirePaths: Object.fromEntries(
      Object.entries(snap.wirePaths).map(([k, v]) => [
        k,
        v.map((p) => [p[0], p[1]] as [number, number]),
      ])
    ),
    strokes: snap.strokes.map((s) => ({
      color: s.color,
      points: s.points.map((p) => [p[0], p[1]] as [number, number]),
    })),
    comments: snap.comments.map((c) => ({ ...c })),
  };
}

export function Workbench({ initialCircuit, initialLibrary }: WorkbenchProps) {
  const [library, setLibrary] = useState<ComponentLibrary>(() =>
    mergeLibraries(initialLibrary, initialCircuit?.data.components)
  );
  const [circuitId, setCircuitId] = useState<string | null>(
    initialCircuit?.id ?? null
  );
  const [isTemplate, setIsTemplate] = useState<boolean>(
    initialCircuit?.isTemplate ?? false
  );
  const [title, setTitle] = useState<string>(
    initialCircuit?.title ?? "Untitled Circuit"
  );
  const [description, setDescription] = useState<string>(
    initialCircuit?.description ?? ""
  );

  const [nodes, setNodes] = useState<CircuitNodeData[]>(
    () => initialCircuit?.data.nodes ?? []
  );
  const [wirePaths, setWirePaths] = useState<Record<string, [number, number][]>>(
    () => initialCircuit?.data.wire_paths ?? {}
  );
  const [strokes, setStrokes] = useState<StrokeData[]>(
    () => initialCircuit?.data.strokes ?? []
  );
  const [comments, setComments] = useState<CommentData[]>(
    () => initialCircuit?.data.comments ?? []
  );

  const [selectedNodeId, setSelectedNodeId] = useState<number | null>(null);
  const [selectedWire, setSelectedWire] = useState<[number, number] | null>(null);

  // Undo/Redo stacks
  const [history, setHistory] = useState<BoardSnapshot[]>([]);
  const [future, setFuture] = useState<BoardSnapshot[]>([]);
  const latestBoardRef = useRef<BoardSnapshot>({
    nodes,
    wirePaths,
    strokes,
    comments,
  });
  useEffect(() => {
    latestBoardRef.current = { nodes, wirePaths, strokes, comments };
  }, [nodes, wirePaths, strokes, comments]);

  const pushHistory = useCallback(() => {
    setHistory((prev) => [...prev.slice(-39), cloneSnapshot(latestBoardRef.current)]);
    setFuture([]);
  }, []);

  const undo = useCallback(() => {
    setHistory((prev) => {
      if (prev.length === 0) return prev;
      const target = prev[prev.length - 1];
      setFuture((f) => [cloneSnapshot(latestBoardRef.current), ...f.slice(0, 39)]);
      setNodes(target.nodes);
      setWirePaths(target.wirePaths);
      setStrokes(target.strokes);
      setComments(target.comments);
      setSelectedNodeId(null);
      setSelectedWire(null);
      return prev.slice(0, -1);
    });
  }, []);

  const redo = useCallback(() => {
    setFuture((prev) => {
      if (prev.length === 0) return prev;
      const [target, ...rest] = prev;
      setHistory((h) => [...h.slice(-39), cloneSnapshot(latestBoardRef.current)]);
      setNodes(target.nodes);
      setWirePaths(target.wirePaths);
      setStrokes(target.strokes);
      setComments(target.comments);
      setSelectedNodeId(null);
      setSelectedWire(null);
      return rest;
    });
  }, []);

  // Workbench UI state
  const [tool, setTool] = useState<WorkbenchTool>("select");
  const [placing, setPlacing] = useState<string | null>(null);
  const [penColorIdx, setPenColorIdx] = useState(0);
  const [snapEnabled, setSnapEnabled] = useState(true);
  const [darkMode, setDarkMode] = useState(false);
  const [zoom, setZoom] = useState(1.0);
  const [panX, setPanX] = useState(40);
  const [panY, setPanY] = useState(30);
  const [spaceDown, setSpaceDown] = useState(false);

  const [statusMsg, setStatusMsg] = useState<{ text: string; ok: boolean }>({
    text: "Ready — no signup required. Click switches or pick a part to start building.",
    ok: true,
  });
  const [cursorCoords, setCursorCoords] = useState<[number, number]>([0, 0]);
  const [partQuery, setPartQuery] = useState("");
  const [collapsedCats, setCollapsedCats] = useState<Record<string, boolean>>({});

  // Modal states
  const [renameNodeId, setRenameNodeId] = useState<number | null>(null);
  const [bitsNodeId, setBitsNodeId] = useState<number | null>(null);
  const [commentModal, setCommentModal] = useState<
    | { mode: "add"; x: number; y: number }
    | { mode: "edit"; id: number; initialText: string }
    | null
  >(null);
  const [createGateOpen, setCreateGateOpen] = useState(false);
  const [createGateSaving, setCreateGateSaving] = useState(false);
  const [createGateError, setCreateGateError] = useState<string | null>(null);
  const [truthTable, setTruthTable] = useState<TruthTableResult | null>(null);
  const [saveShareOpen, setSaveShareOpen] = useState(false);
  const [saveShareSaving, setSaveShareSaving] = useState(false);
  const [saveShareError, setSaveShareError] = useState<string | null>(null);
  const [circuitsOpen, setCircuitsOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const partFilterRef = useRef<HTMLInputElement>(null);

  // Sync theme attribute & localStorage
  useEffect(() => {
    const saved = window.localStorage.getItem("logicsim-theme");
    if (saved === "dark") {
      const id = window.requestAnimationFrame(() => setDarkMode(true));
      return () => window.cancelAnimationFrame(id);
    }
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute(
      "data-theme",
      darkMode ? "dark" : "light"
    );
    window.localStorage.setItem("logicsim-theme", darkMode ? "dark" : "light");
  }, [darkMode]);

  const say = useCallback((text: string, ok = true) => {
    setStatusMsg({ text, ok });
  }, []);

  // Live 60fps Circuit Simulation
  const evalState = useMemo(() => {
    try {
      return { values: evaluateCircuit(nodes, library), error: null as string | null };
    } catch (err) {
      const fallback: Record<number, boolean[]> = {};
      for (const n of nodes) {
        try {
          const info = getNodePinInfo(n, library);
          fallback[n.id] = Array.from(
            { length: Math.max(1, info.nOutputs, n.kind === "7-SEGMENT" ? 7 : 0) },
            () => false
          );
        } catch {
          fallback[n.id] = [false];
        }
      }
      return {
        values: fallback,
        error: err instanceof Error ? err.message : "Evaluation error",
      };
    }
  }, [nodes, library]);

  const selectedNode = useMemo(
    () => nodes.find((n) => n.id === selectedNodeId) ?? null,
    [nodes, selectedNodeId]
  );

  const categories = useMemo(() => {
    const all = getLibraryCategories(library);
    const q = partQuery.trim().toLowerCase();
    if (!q) return all;
    return all
      .map((cat) => ({
        ...cat,
        kinds: cat.kinds.filter(
          (k) =>
            k.toLowerCase().includes(q) || cat.category.toLowerCase().includes(q)
        ),
      }))
      .filter((cat) => cat.kinds.length > 0);
  }, [library, partQuery]);

  // --- Board Mutators ---
  const handlePlaceNode = useCallback(
    (kind: string, x: number, y: number) => {
      try {
        pushHistory();
        const node = createNode(latestBoardRef.current.nodes, kind, x, y, library);
        setNodes((prev) => [...prev, node]);
        setSelectedNodeId(node.id);
        setPlacing(null);
        if (isParametricKind(kind)) {
          say("Right-click or click Set Bits to configure bit width", true);
        } else {
          say(`Placed ${node.name} (${kind})`, true);
        }
      } catch (err) {
        say(err instanceof Error ? err.message : "Could not place part", false);
      }
    },
    [library, pushHistory, say]
  );

  const handleMoveNode = useCallback((nodeId: number, x: number, y: number) => {
    setNodes((prev) =>
      prev.map((n) => (n.id === nodeId ? { ...n, x, y } : n))
    );
  }, []);

  const handleToggleSwitch = useCallback((nodeId: number) => {
    setNodes((prev) =>
      prev.map((n) => (n.id === nodeId ? { ...n, state: !n.state } : n))
    );
  }, []);

  const handleSetMomentary = useCallback((nodeId: number, pressed: boolean) => {
    setNodes((prev) =>
      prev.map((n) => (n.id === nodeId ? { ...n, state: pressed } : n))
    );
  }, []);

  const handleConnectWire = useCallback(
    (
      srcId: number,
      pin: number,
      dstId: number,
      slot: number,
      waypoints: [number, number][]
    ) => {
      const check = canConnect(
        latestBoardRef.current.nodes,
        srcId,
        pin,
        dstId,
        slot,
        library
      );
      if (!check.ok) {
        say(check.error, false);
        return;
      }
      pushHistory();
      setNodes((prev) =>
        prev.map((n) => {
          if (n.id !== dstId) return n;
          const nextInputs = [...n.inputs];
          nextInputs[slot] = [srcId, pin];
          return { ...n, inputs: nextInputs };
        })
      );
      setWirePaths((prev) => {
        const next = { ...prev };
        if (waypoints.length > 0) {
          next[`${dstId}:${slot}`] = waypoints;
        } else {
          delete next[`${dstId}:${slot}`];
        }
        return next;
      });
      setSelectedWire(null);
      say("Connected wire", true);
    },
    [library, pushHistory, say]
  );

  const handleDisconnectWire = useCallback(
    (dstId: number, slot: number, silent = false) => {
      pushHistory();
      setNodes((prev) =>
        prev.map((n) => {
          if (n.id !== dstId) return n;
          const nextInputs = [...n.inputs];
          nextInputs[slot] = null;
          return { ...n, inputs: nextInputs };
        })
      );
      setWirePaths((prev) => {
        const next = { ...prev };
        delete next[`${dstId}:${slot}`];
        return next;
      });
      setSelectedWire((prev) =>
        prev && prev[0] === dstId && prev[1] === slot ? null : prev
      );
      if (!silent) say("Link deleted", true);
    },
    [pushHistory, say]
  );

  const handleDeleteNode = useCallback(
    (nodeId: number) => {
      pushHistory();
      setNodes((prev) =>
        prev
          .filter((n) => n.id !== nodeId)
          .map((n) => ({
            ...n,
            inputs: n.inputs.map((ref) => (ref && ref[0] === nodeId ? null : ref)),
          }))
      );
      setWirePaths((prev) => {
        const next: Record<string, [number, number][]> = {};
        const currentNodes = latestBoardRef.current.nodes;
        for (const [k, v] of Object.entries(prev)) {
          const [dstStr, slotStr] = k.split(":");
          const dId = Number(dstStr);
          const sIdx = Number(slotStr);
          if (dId === nodeId) continue;
          const dst = currentNodes.find((n) => n.id === dId);
          if (dst && dst.inputs[sIdx]?.[0] === nodeId) continue;
          next[k] = v;
        }
        return next;
      });
      setSelectedNodeId((prev) => (prev === nodeId ? null : prev));
      setSelectedWire((prev) => (prev && prev[0] === nodeId ? null : prev));
      say("Component deleted", true);
    },
    [pushHistory, say]
  );

  const handleDuplicateNode = useCallback(
    (nodeId: number) => {
      const source = latestBoardRef.current.nodes.find((n) => n.id === nodeId);
      if (!source) return;
      try {
        pushHistory();
        const dup = createNode(
          latestBoardRef.current.nodes,
          source.kind,
          source.x + GRID_SIZE * 2,
          source.y + GRID_SIZE * 2,
          library
        );
        if (source.bits !== undefined && source.bits !== dup.bits) {
          const sized = setNodeBits([dup], {}, dup.id, source.bits).nodes[0];
          dup.bits = sized.bits;
          dup.inputs = sized.inputs;
        }
        if (source.state !== undefined) {
          dup.state = source.state;
        }
        setNodes((prev) => [...prev, dup]);
        setSelectedNodeId(dup.id);
        say(`Duplicated ${source.name} → ${dup.name}`, true);
      } catch (err) {
        say(err instanceof Error ? err.message : "Could not duplicate part", false);
      }
    },
    [library, pushHistory, say]
  );

  const handleNudgeNode = useCallback(
    (nodeId: number, dx: number, dy: number) => {
      pushHistory();
      setNodes((prev) =>
        prev.map((n) => (n.id === nodeId ? { ...n, x: n.x + dx, y: n.y + dy } : n))
      );
    },
    [pushHistory]
  );

  const handleRenameSubmit = (newName: string) => {
    if (renameNodeId === null) return;
    pushHistory();
    setNodes((prev) =>
      prev.map((n) => (n.id === renameNodeId ? { ...n, name: newName } : n))
    );
    setRenameNodeId(null);
    say(`Renamed to '${newName}'`, true);
  };

  const handleSetBitsSubmit = (newBits: number) => {
    if (bitsNodeId === null) return;
    try {
      pushHistory();
      const updated = setNodeBits(nodes, wirePaths, bitsNodeId, newBits);
      setNodes(updated.nodes);
      setWirePaths(updated.wirePaths);
      setSelectedWire(null);
      setBitsNodeId(null);
      say(`Updated bit width to ${newBits}-bit`, true);
    } catch (err) {
      say(err instanceof Error ? err.message : "Failed to update bits", false);
    }
  };

  // --- Comments & Strokes ---
  const handleAddStroke = useCallback(
    (stroke: StrokeData) => {
      pushHistory();
      setStrokes((prev) => [...prev, stroke]);
    },
    [pushHistory]
  );

  const handleDeleteStroke = useCallback(
    (index: number) => {
      pushHistory();
      setStrokes((prev) => prev.filter((_, i) => i !== index));
      say("Stroke deleted", true);
    },
    [pushHistory, say]
  );

  const handleClearStrokes = useCallback(() => {
    pushHistory();
    setStrokes([]);
    say("All pen strokes cleared", true);
  }, [pushHistory, say]);

  const handleCommentSubmit = (text: string) => {
    if (!commentModal) return;
    pushHistory();
    if (commentModal.mode === "add") {
      if (text) {
        const nextId =
          comments.length > 0 ? Math.max(...comments.map((c) => c.id)) + 1 : 1;
        setComments((prev) => [
          ...prev,
          { id: nextId, x: commentModal.x, y: commentModal.y, text },
        ]);
      }
    } else {
      if (text) {
        setComments((prev) =>
          prev.map((c) => (c.id === commentModal.id ? { ...c, text } : c))
        );
      } else {
        setComments((prev) => prev.filter((c) => c.id !== commentModal.id));
      }
    }
    setCommentModal(null);
  };

  const handleMoveComment = useCallback(
    (commentId: number, x: number, y: number) => {
      setComments((prev) =>
        prev.map((c) => (c.id === commentId ? { ...c, x, y } : c))
      );
    },
    []
  );

  const handleDeleteComment = useCallback(
    (commentId: number) => {
      pushHistory();
      setComments((prev) => prev.filter((c) => c.id !== commentId));
      say("Comment deleted", true);
    },
    [pushHistory, say]
  );

  // --- Tool Selection ---
  const selectTool = useCallback(
    (next: WorkbenchTool) => {
      setTool(next);
      if (next !== "select") {
        setPlacing(null);
        setSelectedNodeId(null);
        setSelectedWire(null);
      }
      const hints: Record<WorkbenchTool, string> = {
        select: "",
        pan: "Pan: drag anywhere to move across the worktable (Esc exits)",
        delete_link: "Delete Link: click any wire or wired input pin to remove it (Esc exits)",
        pen: "Pen: drag to sketch annotations, right-click a stroke to erase (Esc exits)",
        text: "Text Box: click anywhere on the canvas to drop a note (Esc exits)",
      };
      if (hints[next]) say(hints[next], true);
    },
    [say]
  );

  const handleDeleteLinkButton = () => {
    if (selectedWire) {
      handleDisconnectWire(selectedWire[0], selectedWire[1]);
      return;
    }
    selectTool(tool === "delete_link" ? "select" : "delete_link");
  };

  // --- Viewport ---
  const handleViewportChange = useCallback(
    (nextZoom: number, nextPanX: number, nextPanY: number) => {
      setZoom(nextZoom);
      setPanX(nextPanX);
      setPanY(nextPanY);
    },
    []
  );

  const zoomCenter = (factor: number) => {
    const nextZoom = Math.max(
      MIN_ZOOM,
      Math.min(MAX_ZOOM, Number((zoom * factor).toFixed(4)))
    );
    if (nextZoom === zoom) return;
    const cx = 420;
    const cy = 280;
    const wx = (cx - panX) / zoom;
    const wy = (cy - panY) / zoom;
    setZoom(nextZoom);
    setPanX(cx - wx * nextZoom);
    setPanY(cy - wy * nextZoom);
  };

  const resetView = () => {
    setZoom(1.0);
    setPanX(40);
    setPanY(30);
  };

  const fitView = () => {
    if (nodes.length === 0) {
      resetView();
      return;
    }
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const n of nodes) {
      const [w, h] = nodeSize(n, library);
      minX = Math.min(minX, n.x);
      minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + w);
      maxY = Math.max(maxY, n.y + h + 20);
    }
    const pad = 60;
    const vw = Math.max(window.innerWidth - 260, 400);
    const vh = Math.max(window.innerHeight - 160, 300);
    const bw = Math.max(maxX - minX, 120);
    const bh = Math.max(maxY - minY, 120);
    const nextZoom = Math.max(
      MIN_ZOOM,
      Math.min(1.5, Math.min((vw - pad * 2) / bw, (vh - pad * 2) / bh))
    );
    setZoom(Number(nextZoom.toFixed(3)));
    setPanX((vw - bw * nextZoom) / 2 - minX * nextZoom);
    setPanY((vh - bh * nextZoom) / 2 - minY * nextZoom);
  };

  // --- Serialization & Full-Stack API Integration ---
  const buildSerializedCircuit = useCallback((): SerializedCircuit => {
    const data: SerializedCircuit = {
      nodes,
      ...(Object.keys(library).length > 0 ? { components: library } : {}),
      ...(Object.keys(wirePaths).length > 0 ? { wire_paths: wirePaths } : {}),
      ...(strokes.length > 0 ? { strokes } : {}),
      ...(comments.length > 0 ? { comments } : {}),
    };
    return data;
  }, [nodes, library, wirePaths, strokes, comments]);

  const handleSaveToServer = async (
    nextTitle: string,
    nextDescription: string,
    asNew: boolean
  ): Promise<string | null> => {
    setSaveShareSaving(true);
    setSaveShareError(null);
    try {
      const payload = {
        title: nextTitle.trim() || "Untitled Circuit",
        description: nextDescription.trim(),
        data: buildSerializedCircuit(),
      };
      const url = !asNew && circuitId ? `/api/circuits/${circuitId}` : "/api/circuits";
      const method = !asNew && circuitId ? "PUT" : "POST";

      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const body = (await res.json()) as { circuit?: CircuitRecord; error?: string };
      if (!res.ok || !body.circuit) {
        throw new Error(body.error ?? "Failed to save circuit");
      }

      setCircuitId(body.circuit.id);
      setIsTemplate(false);
      setTitle(body.circuit.title);
      setDescription(body.circuit.description);
      window.history.replaceState(null, "", `/c/${body.circuit.id}`);
      say(`Saved to server — shareable at /c/${body.circuit.id}`, true);
      return body.circuit.id;
    } catch (err) {
      setSaveShareError(err instanceof Error ? err.message : "Save failed");
      return null;
    } finally {
      setSaveShareSaving(false);
    }
  };

  const handleOpenCircuitById = async (id: string) => {
    try {
      const res = await fetch(`/api/circuits/${encodeURIComponent(id)}`);
      const body = (await res.json()) as { circuit?: CircuitRecord; error?: string };
      if (!res.ok || !body.circuit) {
        throw new Error(body.error ?? "Circuit not found");
      }
      const rec = body.circuit;
      const mergedLib = mergeLibraries(library, rec.data.components);
      setLibrary(mergedLib);
      setCircuitId(rec.id);
      setIsTemplate(rec.isTemplate);
      setTitle(rec.title);
      setDescription(rec.description);
      setNodes(rec.data.nodes);
      setWirePaths(rec.data.wire_paths ?? {});
      setStrokes(rec.data.strokes ?? []);
      setComments(rec.data.comments ?? []);
      setHistory([]);
      setFuture([]);
      setSelectedNodeId(null);
      setSelectedWire(null);
      setPlacing(null);
      setCircuitsOpen(false);
      resetView();
      window.history.replaceState(null, "", `/c/${rec.id}`);
      say(`Loaded '${rec.title}'`, true);
    } catch (err) {
      say(err instanceof Error ? err.message : "Could not open circuit", false);
    }
  };

  const handleDeleteSavedCircuit = async (id: string) => {
    const res = await fetch(`/api/circuits/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
    if (!res.ok) {
      const body = (await res.json()) as { error?: string };
      say(body.error ?? "Could not delete circuit", false);
      return;
    }
    if (circuitId === id) {
      setCircuitId(null);
      setIsTemplate(false);
      window.history.replaceState(null, "", "/");
    }
    say("Saved circuit deleted", true);
  };

  const handleCreateCustomGate = async (name: string, category: string) => {
    setCreateGateSaving(true);
    setCreateGateError(null);
    try {
      const res = await fetch("/api/components", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, category, nodes }),
      });
      const body = (await res.json()) as {
        component?: CustomGateDefinition;
        error?: string;
      };
      if (!res.ok || !body.component) {
        throw new Error(body.error ?? "Could not create custom gate");
      }
      const created = body.component;
      setLibrary((prev) => ({ ...prev, [created.name]: created }));
      setCreateGateOpen(false);
      say(`Custom gate '${created.name}' saved to library`, true);
    } catch (err) {
      setCreateGateError(
        err instanceof Error ? err.message : "Failed to create custom gate"
      );
    } finally {
      setCreateGateSaving(false);
    }
  };

  const handleDeleteCustomGate = async (name: string) => {
    const inUse = nodes.some((n) => n.kind === name);
    if (inUse) {
      say(`Remove '${name}' from the board before deleting it from the library`, false);
      return;
    }
    const res = await fetch(`/api/components/${encodeURIComponent(name)}`, {
      method: "DELETE",
    });
    if (!res.ok) {
      say(`Could not delete '${name}'`, false);
      return;
    }
    setLibrary((prev) => {
      const next = { ...prev };
      delete next[name];
      return next;
    });
    if (placing === name) setPlacing(null);
    say(`Deleted custom component '${name}'`, true);
  };

  const handleShowTruthTable = async () => {
    try {
      // Compute immediately client-side & also verify through backend API
      const localTable = computeTruthTable(nodes, library);
      setTruthTable(localTable);
      // Fire background server verification (non-blocking)
      void fetch("/api/truth-table", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ data: buildSerializedCircuit() }),
      })
        .then(async (r) => {
          if (r.ok) {
            const serverTable = (await r.json()) as TruthTableResult;
            setTruthTable(serverTable);
          }
        })
        .catch(() => {});
    } catch (err) {
      say(
        err instanceof Error ? err.message : "Cannot generate truth table",
        false
      );
    }
  };

  const handleExportJson = () => {
    const data = buildSerializedCircuit();
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const slug = (title || "circuit")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/(^-|-$)/g, "");
    a.href = url;
    a.download = `${slug || "circuit"}.json`;
    a.click();
    URL.revokeObjectURL(url);
    say("Exported circuit JSON (compatible with Python view.py)", true);
  };

  const handleImportJson = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const text = await file.text();
      const raw = JSON.parse(text) as unknown;
      const { circuit, mergedLibrary } = normalizeCircuit(raw, library);

      // Persist newly imported custom gates to server library
      if (circuit.components) {
        for (const def of Object.values(circuit.components)) {
          if (!(def.name in library)) {
            void fetch("/api/components", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ definition: def }),
            });
          }
        }
      }

      pushHistory();
      setLibrary(mergedLibrary);
      setNodes(circuit.nodes);
      setWirePaths(circuit.wire_paths ?? {});
      setStrokes(circuit.strokes ?? []);
      setComments(circuit.comments ?? []);
      setCircuitId(null);
      setIsTemplate(false);
      setTitle(file.name.replace(/\.json$/i, "") || "Imported Circuit");
      setDescription("");
      setSelectedNodeId(null);
      setSelectedWire(null);
      window.history.replaceState(null, "", "/");
      resetView();
      say(`Imported '${file.name}' (${circuit.nodes.length} parts)`, true);
    } catch (err) {
      say(
        err instanceof Error ? err.message : "Could not import JSON file",
        false
      );
    }
  };

  const handleNewBoard = () => {
    if (
      (nodes.length > 0 || strokes.length > 0 || comments.length > 0) &&
      !window.confirm("Start a fresh blank circuit? Unsaved changes will be cleared.")
    ) {
      return;
    }
    pushHistory();
    setNodes([]);
    setWirePaths({});
    setStrokes([]);
    setComments([]);
    setCircuitId(null);
    setIsTemplate(false);
    setTitle("Untitled Circuit");
    setDescription("");
    setSelectedNodeId(null);
    setSelectedWire(null);
    setPlacing(null);
    window.history.replaceState(null, "", "/");
    resetView();
    say("New blank canvas ready", true);
  };

  const handleClearBoard = () => {
    if (nodes.length === 0 && strokes.length === 0 && comments.length === 0) return;
    if (!window.confirm("Remove every part, wire, stroke, and note from the board?")) {
      return;
    }
    pushHistory();
    setNodes([]);
    setWirePaths({});
    setStrokes([]);
    setComments([]);
    setSelectedNodeId(null);
    setSelectedWire(null);
    setPlacing(null);
    say("Board cleared", true);
  };

  // --- Comprehensive Keyboard Shortcuts ---
  const keyHandlerRef = useRef<(e: KeyboardEvent) => void>(() => {});

  useEffect(() => {
    keyHandlerRef.current = (e: KeyboardEvent) => {
      const target = e.target;
      const isTyping =
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);

      if (isTyping) return;

      const mod = e.ctrlKey || e.metaKey;
      const lower = e.key.toLowerCase();
      const otherModalOpen = Boolean(
        renameNodeId !== null ||
          bitsNodeId !== null ||
          commentModal ||
          createGateOpen ||
          truthTable ||
          saveShareOpen ||
          circuitsOpen
      );

      // Toggle shortcuts guide with ? (Shift+/) when no other modal is open
      if (e.key === "?" && !mod && !e.altKey && !otherModalOpen) {
        e.preventDefault();
        setShortcutsOpen((prev) => !prev);
        return;
      }

      // If any modal is open, let modal's own Escape handler handle it
      if (otherModalOpen || shortcutsOpen) return;

      // Ctrl/Cmd shortcuts
      if (mod) {
        if (lower === "z") {
          e.preventDefault();
          if (e.shiftKey) redo();
          else undo();
          return;
        }
        if (lower === "y") {
          e.preventDefault();
          redo();
          return;
        }
        if (lower === "s") {
          e.preventDefault();
          setSaveShareError(null);
          setSaveShareOpen(true);
          return;
        }
        if (lower === "o") {
          e.preventDefault();
          setCircuitsOpen(true);
          return;
        }
        if (lower === "e") {
          e.preventDefault();
          handleExportJson();
          return;
        }
        if (e.key === "0") {
          e.preventDefault();
          resetView();
          say("Zoom reset to 100%", true);
          return;
        }
        return;
      }

      if (e.altKey) return;

      // Escape: cancel placement / selection / tool
      if (e.key === "Escape") {
        setPlacing(null);
        setSelectedNodeId(null);
        setSelectedWire(null);
        if (tool !== "select") selectTool("select");
        return;
      }

      // Delete / Backspace
      if (e.key === "Delete" || e.key === "Backspace") {
        e.preventDefault();
        if (selectedWire) {
          handleDisconnectWire(selectedWire[0], selectedWire[1]);
        } else if (selectedNodeId !== null) {
          handleDeleteNode(selectedNodeId);
        }
        return;
      }

      // F2: Rename selected component
      if (e.key === "F2") {
        e.preventDefault();
        if (selectedNodeId !== null) {
          setRenameNodeId(selectedNodeId);
        } else {
          say("Select a component first, then press F2 to rename", false);
        }
        return;
      }

      // Space: hold to pan
      if (e.code === "Space" && !e.repeat) {
        e.preventDefault();
        setSpaceDown(true);
        return;
      }

      // Enter: toggle selected SWITCH
      if (e.key === "Enter" && selectedNode?.kind === "SWITCH") {
        e.preventDefault();
        handleToggleSwitch(selectedNode.id);
        return;
      }

      // Arrow keys: nudge selected node
      if (
        selectedNodeId !== null &&
        (e.key === "ArrowUp" ||
          e.key === "ArrowDown" ||
          e.key === "ArrowLeft" ||
          e.key === "ArrowRight")
      ) {
        e.preventDefault();
        const step = e.shiftKey ? 4 : GRID_SIZE;
        const dx = e.key === "ArrowLeft" ? -step : e.key === "ArrowRight" ? step : 0;
        const dy = e.key === "ArrowUp" ? -step : e.key === "ArrowDown" ? step : 0;
        handleNudgeNode(selectedNodeId, dx, dy);
        return;
      }

      // Focus parts filter with /
      if (e.key === "/") {
        e.preventDefault();
        partFilterRef.current?.focus();
        partFilterRef.current?.select();
        return;
      }

      // Zoom +/-
      if (e.key === "+" || e.key === "=") {
        e.preventDefault();
        zoomCenter(1.15);
        return;
      }
      if (e.key === "-") {
        e.preventDefault();
        zoomCenter(1 / 1.15);
        return;
      }

      // Quick-place number keys (1..9, 0)
      if (!e.shiftKey && e.key in QUICK_PLACE_KEYS) {
        const kind = QUICK_PLACE_KEYS[e.key];
        e.preventDefault();
        if (tool !== "select") setTool("select");
        if (placing === kind) {
          setPlacing(null);
          say("", true);
        } else {
          setPlacing(kind);
          say(
            `Placing ${kind} (key ${e.key}): click canvas to drop (Esc cancels)`,
            true
          );
        }
        return;
      }

      // Single-letter tool & workbench shortcuts
      switch (lower) {
        case "v":
          selectTool("select");
          return;
        case "h":
          selectTool("pan");
          return;
        case "x":
          handleDeleteLinkButton();
          return;
        case "p":
          selectTool("pen");
          return;
        case "i":
          setPenColorIdx((i) => (i + 1) % PEN_COLORS.length);
          return;
        case "n":
          selectTool("text");
          return;
        case "b":
          if (selectedNode && isParametricKind(selectedNode.kind)) {
            setBitsNodeId(selectedNode.id);
          } else {
            say(
              "Select an adder, encoder, decoder, mux, or demux, then press B to set bits",
              false
            );
          }
          return;
        case "d":
          if (selectedNodeId !== null) {
            handleDuplicateNode(selectedNodeId);
          } else {
            say("Select a component first, then press D to duplicate", false);
          }
          return;
        case "f":
          fitView();
          say("Fitted circuit to view", true);
          return;
        case "g":
          setSnapEnabled((prev) => {
            say(`Snap to grid: ${!prev ? "ON" : "OFF"}`, true);
            return !prev;
          });
          return;
        case "m":
          setDarkMode((prev) => !prev);
          return;
        case "t":
          void handleShowTruthTable();
          return;
        case "c":
          setCreateGateError(null);
          setCreateGateOpen(true);
          return;
      }
    };
  });

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => keyHandlerRef.current(e);
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === "Space") {
        setSpaceDown(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
    };
  }, []);

  const activeSwitchStates = useMemo(
    () => getTerminals(nodes).switches.map((s) => Boolean(s.state)),
    [nodes]
  );

  const penColor = PEN_COLORS[penColorIdx];
  const renameTarget = nodes.find((n) => n.id === renameNodeId) ?? null;
  const bitsTarget = nodes.find((n) => n.id === bitsNodeId) ?? null;

  return (
    <div
      className="flex flex-col h-screen w-screen overflow-hidden"
      style={{ background: "var(--bg-chrome)", color: "var(--text-primary)" }}
    >
      {/* Hidden JSON importer */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".json,application/json"
        className="hidden"
        onChange={handleImportJson}
      />

      {/* ROW 1: Top Header — Brand, Circuit Title, Cloud/File Actions, Mode Toggles */}
      <header
        className="flex items-center justify-between gap-2 px-3 py-1.5 border-b overflow-x-auto shrink-0"
        style={{
          background: "var(--bg-chrome)",
          borderColor: "var(--border-subtle)",
        }}
      >
        <div className="flex items-center gap-2.5 min-w-0 shrink-0">
          <div className="flex items-center gap-2 shrink-0">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/icon.png"
              alt="LogicSim"
              className="w-6 h-6 rounded"
            />
            <span className="text-sm font-bold tracking-tight hidden sm:inline">
              LogicSim
            </span>
          </div>

          <div
            className="h-4 w-px shrink-0"
            style={{ background: "var(--border-subtle)" }}
          />

          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            aria-label="Circuit title"
            className="bg-transparent text-xs font-semibold px-2 py-1 rounded border border-transparent hover:border-[var(--border-subtle)] focus:border-[var(--text-accent)] focus:bg-[var(--bg-surface)] focus:outline-none w-44 sm:w-52 truncate"
          />

          {circuitId && (
            <span
              className="hidden md:inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-mono border"
              style={{
                background: "var(--bg-surface)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-secondary)",
              }}
              title={isTemplate ? "Starter Template" : "Saved Circuit ID"}
            >
              {isTemplate ? "TEMPLATE" : `/c/${circuitId}`}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <ToolbarBtn
            icon={<FolderOpen className="w-3.5 h-3.5" />}
            label="Circuits"
            onClick={() => setCircuitsOpen(true)}
            title="Browse saved circuits & starter templates (Ctrl+O)"
          />
          <ToolbarBtn
            icon={<FilePlus className="w-3.5 h-3.5" />}
            label="New"
            onClick={handleNewBoard}
            title="Start a blank circuit"
          />
          <ToolbarBtn
            icon={<Share2 className="w-3.5 h-3.5" />}
            label="Save & Share"
            primary
            onClick={() => {
              setSaveShareError(null);
              setSaveShareOpen(true);
            }}
            title="Save to database & get a shareable link (Ctrl+S)"
          />
          <ToolbarBtn
            icon={<Upload className="w-3.5 h-3.5" />}
            label="Import"
            onClick={() => fileInputRef.current?.click()}
            title="Import .json circuit (compatible with Python view.py)"
          />
          <ToolbarBtn
            icon={<Download className="w-3.5 h-3.5" />}
            label="Export"
            onClick={handleExportJson}
            title="Export .json circuit file (Ctrl+E)"
          />

          <Divider />

          <ToolbarBtn
            icon={<Cpu className="w-3.5 h-3.5" />}
            label="Create Gate"
            onClick={() => {
              setCreateGateError(null);
              setCreateGateOpen(true);
            }}
            title="Turn current board into a reusable custom IC (C)"
          />
          <ToolbarBtn
            icon={<Table2 className="w-3.5 h-3.5" />}
            label="Truth Table"
            onClick={handleShowTruthTable}
            title="Evaluate all switch combinations (T)"
          />
          <ToolbarBtn
            icon={<Trash2 className="w-3.5 h-3.5" />}
            label="Clear"
            onClick={handleClearBoard}
            title="Clear the entire board"
          />

          <Divider />

          <ToolbarBtn
            icon={<Grid className="w-3.5 h-3.5" />}
            label={snapEnabled ? "Snap: ON" : "Snap: OFF"}
            active={snapEnabled}
            onClick={() => setSnapEnabled((s) => !s)}
            title="Toggle 20px grid snapping (G)"
          />
          <ToolbarBtn
            icon={darkMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
            label={darkMode ? "Light" : "Dark"}
            onClick={() => setDarkMode((d) => !d)}
            title="Switch color theme (M)"
          />
          <ToolbarBtn
            icon={<Keyboard className="w-3.5 h-3.5" />}
            label="Shortcuts"
            active={shortcutsOpen}
            onClick={() => setShortcutsOpen(true)}
            title="Keyboard shortcuts & controls guide (?)"
          />
        </div>
      </header>

      {/* ROW 2: Tooling Bar — Tools, Ink, Part Actions, History, Zoom */}
      <div
        className="flex items-center justify-between gap-2 px-3 py-1 border-b overflow-x-auto shrink-0"
        style={{
          background: "var(--bg-surface)",
          borderColor: "var(--border-subtle)",
        }}
      >
        <div className="flex items-center gap-1 shrink-0">
          <ToolbarBtn
            icon={<MousePointer2 className="w-3.5 h-3.5" />}
            label="Select"
            active={tool === "select"}
            onClick={() => selectTool("select")}
            title="Select, move, toggle switches, and draw wires (V / Esc)"
          />
          <ToolbarBtn
            icon={<Hand className="w-3.5 h-3.5" />}
            label="Pan"
            active={tool === "pan"}
            onClick={() => selectTool("pan")}
            title="Pan canvas (H or hold Space + drag)"
          />
          <ToolbarBtn
            icon={<Scissors className="w-3.5 h-3.5" />}
            label="Delete Link"
            active={tool === "delete_link"}
            dangerActive={tool === "delete_link"}
            onClick={handleDeleteLinkButton}
            title="Delete selected wire or click wires to remove (X)"
          />
          <ToolbarBtn
            icon={<Pen className="w-3.5 h-3.5" />}
            label="Pen"
            active={tool === "pen"}
            onClick={() => selectTool("pen")}
            title="Draw freehand annotations (P)"
          />
          <button
            type="button"
            onClick={() =>
              setPenColorIdx((i) => (i + 1) % PEN_COLORS.length)
            }
            className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs font-medium hover:bg-[var(--bg-hover)] transition-colors"
            title="Cycle pen ink color (I)"
          >
            <span
              className="w-2.5 h-2.5 rounded-full border"
              style={{
                background: penColor.hex ?? "var(--text-primary)",
                borderColor: "var(--border-strong)",
              }}
            />
            <span>Ink: {penColor.name}</span>
          </button>
          <ToolbarBtn
            icon={<MessageSquarePlus className="w-3.5 h-3.5" />}
            label="Text Box"
            active={tool === "text"}
            onClick={() => selectTool("text")}
            title="Click canvas to add a sticky note (N)"
          />

          <Divider />

          <ToolbarBtn
            icon={<Pencil className="w-3.5 h-3.5" />}
            label="Rename"
            disabled={!selectedNode}
            onClick={() => {
              if (selectedNode) setRenameNodeId(selectedNode.id);
              else say("Select a component first to rename it", false);
            }}
            title="Rename selected component (F2)"
          />
          <ToolbarBtn
            icon={<SlidersHorizontal className="w-3.5 h-3.5" />}
            label="Set Bits"
            disabled={!selectedNode || !isParametricKind(selectedNode.kind)}
            onClick={() => {
              if (selectedNode && isParametricKind(selectedNode.kind)) {
                setBitsNodeId(selectedNode.id);
              }
            }}
            title="Configure bit width for Adders, Encoders, Decoders, Mux, Demux (B)"
          />

          <Divider />

          <ToolbarBtn
            icon={<Undo2 className="w-3.5 h-3.5" />}
            disabled={history.length === 0}
            onClick={undo}
            title="Undo (Ctrl+Z)"
          />
          <ToolbarBtn
            icon={<Redo2 className="w-3.5 h-3.5" />}
            disabled={future.length === 0}
            onClick={redo}
            title="Redo (Ctrl+Y)"
          />
        </div>

        {/* Zoom Controls */}
        <div className="flex items-center gap-1 shrink-0">
          <ToolbarBtn
            icon={<ZoomOut className="w-3.5 h-3.5" />}
            onClick={() => zoomCenter(1 / 1.15)}
            title="Zoom out (-)"
          />
          <button
            type="button"
            onClick={resetView}
            className="rounded px-2 py-1 text-xs font-mono tabular-nums hover:bg-[var(--bg-hover)] min-w-[48px] text-center"
            title="Reset zoom to 100% (Ctrl+0)"
          >
            {Math.round(zoom * 100)}%
          </button>
          <ToolbarBtn
            icon={<ZoomIn className="w-3.5 h-3.5" />}
            onClick={() => zoomCenter(1.15)}
            title="Zoom in (+)"
          />
          <ToolbarBtn
            icon={<Maximize2 className="w-3.5 h-3.5" />}
            label="Fit"
            onClick={fitView}
            title="Fit circuit to screen (F)"
          />
        </div>
      </div>

      {/* MAIN WORKSPACE: Parts Sidebar + Interactive SVG Canvas */}
      <div className="flex flex-1 min-h-0 overflow-hidden">
        {/* Parts Picker Sidebar */}
        <aside
          className="w-56 shrink-0 border-r flex flex-col min-h-0"
          style={{
            background: "var(--bg-chrome)",
            borderColor: "var(--border-subtle)",
          }}
        >
          <div
            className="p-2 border-b"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            <input
              ref={partFilterRef}
              type="text"
              value={partQuery}
              onChange={(e) => setPartQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Escape") {
                  setPartQuery("");
                  e.currentTarget.blur();
                }
              }}
              placeholder="Filter parts... (/)"
              className="w-full rounded border px-2.5 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-[var(--text-accent)]"
              style={{
                background: "var(--bg-surface)",
                borderColor: "var(--border-subtle)",
              }}
            />
          </div>

          <div className="flex-1 overflow-y-auto p-1.5 space-y-1">
            {categories.map(({ category, kinds }) => {
              const isCollapsed = collapsedCats[category] && !partQuery;
              return (
                <div key={category}>
                  <button
                    type="button"
                    onClick={() =>
                      setCollapsedCats((prev) => ({
                        ...prev,
                        [category]: !prev[category],
                      }))
                    }
                    className="w-full flex items-center gap-1 px-1.5 py-1 text-[11px] font-semibold rounded hover:bg-[var(--bg-hover)] transition-colors"
                    style={{ color: "var(--text-secondary)" }}
                  >
                    {isCollapsed ? (
                      <ChevronRight className="w-3.5 h-3.5 shrink-0" />
                    ) : (
                      <ChevronDown className="w-3.5 h-3.5 shrink-0" />
                    )}
                    <span className="truncate">{category}</span>
                    <span className="ml-auto font-mono text-[10px] opacity-70">
                      {kinds.length}
                    </span>
                  </button>

                  {!isCollapsed && (
                    <div className="mt-0.5 space-y-0.5 pl-1">
                      {kinds.map((kind) => {
                        const isArmed = placing === kind;
                        const isCustom = !BUILTIN_KINDS.has(kind);
                        return (
                          <div
                            key={kind}
                            className="group flex items-center gap-1"
                          >
                            <button
                              type="button"
                              onClick={() => {
                                if (tool !== "select") setTool("select");
                                if (isArmed) {
                                  setPlacing(null);
                                  say("", true);
                                } else {
                                  setPlacing(kind);
                                  say(
                                    `Placing ${kind}: click canvas to drop (Esc or right-click cancels)`,
                                    true
                                  );
                                }
                              }}
                              className="flex-1 flex items-center gap-2 rounded px-2 py-1.5 text-xs font-medium text-left transition-colors"
                              style={{
                                background: isArmed
                                  ? "var(--bg-active)"
                                  : "transparent",
                                color: isArmed
                                  ? "var(--text-accent)"
                                  : "var(--text-primary)",
                              }}
                            >
                              <PartPreviewIcon kind={kind} />
                              <span className="truncate font-mono text-[11px]">
                                {kind}
                              </span>
                              {QUICK_KEY_BY_KIND[kind] && (
                                <kbd
                                  className="ml-auto inline-flex items-center justify-center min-w-[16px] h-4 px-1 rounded border text-[9px] font-mono opacity-60"
                                  style={{
                                    borderColor: "var(--border-strong)",
                                  }}
                                >
                                  {QUICK_KEY_BY_KIND[kind]}
                                </kbd>
                              )}
                            </button>
                            {isCustom && (
                              <button
                                type="button"
                                onClick={() => handleDeleteCustomGate(kind)}
                                className="opacity-0 group-hover:opacity-100 rounded p-1 hover:bg-[var(--bg-danger-active)] transition-opacity"
                                style={{ color: "var(--text-err)" }}
                                title={`Delete custom gate '${kind}'`}
                              >
                                <Trash2 className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div
            className="px-3 py-2 border-t text-[11px]"
            style={{
              borderColor: "var(--border-subtle)",
              color: "var(--text-secondary)",
            }}
          >
            Click a part, then click the grid to place. Drag pins to wire.
          </div>
        </aside>

        {/* Interactive Schematic Canvas */}
        <SchematicCanvas
          nodes={nodes}
          library={library}
          values={evalState.values}
          wirePaths={wirePaths}
          strokes={strokes}
          comments={comments}
          tool={tool}
          placing={placing}
          penColor={penColor.hex}
          snapEnabled={snapEnabled}
          darkMode={darkMode}
          zoom={zoom}
          panX={panX}
          panY={panY}
          selectedNodeId={selectedNodeId}
          selectedWire={selectedWire}
          spaceDown={spaceDown}
          onViewportChange={handleViewportChange}
          onPlaceNode={handlePlaceNode}
          onMoveNode={handleMoveNode}
          onCommitHistory={pushHistory}
          onToggleSwitch={handleToggleSwitch}
          onSetMomentary={handleSetMomentary}
          onConnectWire={handleConnectWire}
          onDisconnectWire={handleDisconnectWire}
          onSelectNode={setSelectedNodeId}
          onSelectWire={setSelectedWire}
          onRenameNode={setRenameNodeId}
          onSetBitsNode={setBitsNodeId}
          onDeleteNode={handleDeleteNode}
          onAddStroke={handleAddStroke}
          onDeleteStroke={handleDeleteStroke}
          onClearStrokes={handleClearStrokes}
          onAddComment={(x, y) => setCommentModal({ mode: "add", x, y })}
          onEditComment={(id) => {
            const target = comments.find((c) => c.id === id);
            if (target) {
              setCommentModal({
                mode: "edit",
                id: target.id,
                initialText: target.text,
              });
            }
          }}
          onMoveComment={handleMoveComment}
          onDeleteComment={handleDeleteComment}
          onCancelMode={() => {
            setPlacing(null);
            if (tool !== "select") selectTool("select");
          }}
          onStatus={say}
          onCursorMove={(wx, wy) => setCursorCoords([wx, wy])}
        />
      </div>

      {/* BOTTOM STATUS BAR */}
      <footer
        className="flex items-center justify-between gap-4 px-3 py-1 border-t text-[11px] shrink-0"
        style={{
          background: "var(--bg-chrome)",
          borderColor: "var(--border-subtle)",
        }}
      >
        <div
          className="truncate font-medium"
          style={{
            color: evalState.error
              ? "var(--text-err)"
              : statusMsg.ok
              ? "var(--text-ok)"
              : "var(--text-err)",
          }}
        >
          {evalState.error ?? statusMsg.text}
        </div>

        <div
          className="flex items-center gap-3 shrink-0 font-mono"
          style={{ color: "var(--text-secondary)" }}
        >
          {selectedNode && (
            <span className="hidden md:inline">
              Selected: {selectedNode.name} ({selectedNode.kind}
              {selectedNode.bits ? ` ${selectedNode.bits}b` : ""})
            </span>
          )}
          <span className="tabular-nums">
            X:{cursorCoords[0]} Y:{cursorCoords[1]}
          </span>
          <span className="hidden lg:inline">
            {nodes.length} parts · Space+Drag pan · Right-click menu
          </span>
          <button
            type="button"
            onClick={() => setShortcutsOpen(true)}
            className="inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] hover:bg-[var(--bg-hover)] transition-colors"
            style={{
              borderColor: "var(--border-subtle)",
              color: "var(--text-primary)",
            }}
            title="Open Keyboard Shortcuts Guide (?)"
          >
            <kbd className="font-mono font-semibold">?</kbd>
            <span>Shortcuts</span>
          </button>
        </div>
      </footer>

      {/* MODALS */}
      {renameTarget && (
        <RenameModal
          currentName={renameTarget.name}
          kind={renameTarget.kind}
          onSubmit={handleRenameSubmit}
          onClose={() => setRenameNodeId(null)}
        />
      )}

      {bitsTarget && (
        <SetBitsModal
          node={bitsTarget}
          onSubmit={handleSetBitsSubmit}
          onClose={() => setBitsNodeId(null)}
        />
      )}

      {commentModal && (
        <CommentModal
          title={commentModal.mode === "add" ? "Add Comment" : "Edit Comment"}
          initialText={
            commentModal.mode === "edit" ? commentModal.initialText : ""
          }
          onSubmit={handleCommentSubmit}
          onClose={() => setCommentModal(null)}
        />
      )}

      {createGateOpen && (
        <CreateGateModal
          nodes={nodes}
          categories={categories.map((c) => c.category)}
          saving={createGateSaving}
          error={createGateError}
          onSubmit={handleCreateCustomGate}
          onClose={() => setCreateGateOpen(false)}
        />
      )}

      {truthTable && (
        <TruthTableModal
          table={truthTable}
          activeInputState={activeSwitchStates}
          onClose={() => setTruthTable(null)}
        />
      )}

      {saveShareOpen && (
        <SaveShareModal
          circuitId={circuitId}
          isTemplate={isTemplate}
          initialTitle={title}
          initialDescription={description}
          saving={saveShareSaving}
          error={saveShareError}
          onSave={handleSaveToServer}
          onClose={() => setSaveShareOpen(false)}
        />
      )}

      {circuitsOpen && (
        <CircuitsBrowserModal
          currentCircuitId={circuitId}
          onSelectCircuit={handleOpenCircuitById}
          onDeleteCircuit={handleDeleteSavedCircuit}
          onClose={() => setCircuitsOpen(false)}
        />
      )}

      {shortcutsOpen && (
        <ShortcutsGuideModal onClose={() => setShortcutsOpen(false)} />
      )}
    </div>
  );
}

function Divider() {
  return (
    <div
      className="h-4 w-px mx-1 shrink-0"
      style={{ background: "var(--border-subtle)" }}
    />
  );
}

function ToolbarBtn({
  icon,
  label,
  active,
  dangerActive,
  primary,
  disabled,
  title,
  onClick,
}: {
  icon: React.ReactNode;
  label?: string;
  active?: boolean;
  dangerActive?: boolean;
  primary?: boolean;
  disabled?: boolean;
  title?: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      title={title}
      className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs font-medium transition-colors disabled:opacity-35 disabled:pointer-events-none hover:bg-[var(--bg-hover)]"
      style={
        primary
          ? {
              background: "var(--text-accent)",
              color: "#ffffff",
            }
          : active
          ? {
              background: dangerActive
                ? "var(--bg-danger-active)"
                : "var(--bg-active)",
              color: dangerActive ? "var(--text-err)" : "var(--text-accent)",
            }
          : undefined
      }
    >
      {icon}
      {label && <span>{label}</span>}
    </button>
  );
}
