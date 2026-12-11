"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  getNodePinInfo,
  isParametricKind,
  isSwitchLike,
} from "@/lib/logic/engine";
import {
  appendGridStep,
  getGateSvgGeometry,
  GRID_SIZE,
  icPinY,
  icTitle,
  inputPort,
  labelY,
  MAX_ZOOM,
  MIN_ZOOM,
  nodeBox,
  nodeSize,
  orthPolyline,
  outputPort,
  pointToSegmentDist,
  PORT_HIT,
  SEVENSEG_PIN_PITCH,
  SEVENSEG_POLYS,
  SEVENSEG_SIZE,
  simplifyOrth,
  snapPoint,
  TITLE_ROW,
} from "@/lib/logic/geometry";
import type {
  CircuitNodeData,
  CommentData,
  ComponentLibrary,
  StrokeData,
} from "@/lib/logic/types";
import { CANVAS_THEMES } from "./theme";

export type WorkbenchTool = "select" | "pan" | "delete_link" | "pen" | "text";

interface WireDraft {
  srcId: number;
  pin: number;
  path: [number, number][];
  pos: [number, number];
  pressPos: [number, number];
  moved: boolean;
}

type ActiveDrag =
  | {
      mode: "pan";
      sx: number;
      sy: number;
      panX: number;
      panY: number;
    }
  | {
      mode: "move_node";
      nodeId: number;
      kind: string;
      pressPos: [number, number];
      dx: number;
      dy: number;
      moved: boolean;
    }
  | {
      mode: "move_comment";
      commentId: number;
      dx: number;
      dy: number;
      moved: boolean;
    }
  | {
      mode: "wire";
      draft: WireDraft;
    }
  | {
      mode: "pen";
      points: [number, number][];
      color: string | null;
    };

interface ContextMenuState {
  x: number;
  y: number;
  items: Array<{
    label: string;
    danger?: boolean;
    action: () => void;
  }>;
}

interface SchematicCanvasProps {
  nodes: CircuitNodeData[];
  library: ComponentLibrary;
  values: Record<number, boolean[]>;
  wirePaths: Record<string, [number, number][]>;
  strokes: StrokeData[];
  comments: CommentData[];
  tool: WorkbenchTool;
  placing: string | null;
  penColor: string | null;
  snapEnabled: boolean;
  darkMode: boolean;
  zoom: number;
  panX: number;
  panY: number;
  selectedNodeId: number | null;
  selectedWire: [number, number] | null;
  spaceDown: boolean;
  onViewportChange: (zoom: number, panX: number, panY: number) => void;
  onPlaceNode: (kind: string, x: number, y: number) => void;
  onMoveNode: (nodeId: number, x: number, y: number) => void;
  onCommitHistory: () => void;
  onToggleSwitch: (nodeId: number) => void;
  onSetMomentary: (nodeId: number, pressed: boolean) => void;
  onConnectWire: (
    srcId: number,
    pin: number,
    dstId: number,
    slot: number,
    waypoints: [number, number][]
  ) => void;
  onDisconnectWire: (dstId: number, slot: number, silent?: boolean) => void;
  onSelectNode: (nodeId: number | null) => void;
  onSelectWire: (wire: [number, number] | null) => void;
  onRenameNode: (nodeId: number) => void;
  onSetBitsNode: (nodeId: number) => void;
  onDeleteNode: (nodeId: number) => void;
  onAddStroke: (stroke: StrokeData) => void;
  onDeleteStroke: (index: number) => void;
  onClearStrokes: () => void;
  onAddComment: (x: number, y: number) => void;
  onEditComment: (commentId: number) => void;
  onMoveComment: (commentId: number, x: number, y: number) => void;
  onDeleteComment: (commentId: number) => void;
  onCancelMode: () => void;
  onStatus: (msg: string, ok?: boolean) => void;
  onCursorMove: (wx: number, wy: number) => void;
}

function commentDimensions(text: string): { w: number; h: number; lines: string[] } {
  const rawLines = text.split("\n");
  const wrapped: string[] = [];
  const maxChars = 34;
  for (const raw of rawLines) {
    if (raw.length <= maxChars) {
      wrapped.push(raw);
      continue;
    }
    const words = raw.split(" ");
    let current = "";
    for (const word of words) {
      if (!current) {
        current = word;
      } else if (current.length + 1 + word.length <= maxChars) {
        current += " " + word;
      } else {
        wrapped.push(current);
        current = word;
      }
    }
    if (current) wrapped.push(current);
  }
  const longest = wrapped.reduce((m, line) => Math.max(m, line.length), 8);
  const w = Math.max(120, Math.min(256, longest * 7 + 22));
  const h = Math.max(34, wrapped.length * 16 + 16);
  return { w, h, lines: wrapped };
}

export function SchematicCanvas({
  nodes,
  library,
  values,
  wirePaths,
  strokes,
  comments,
  tool,
  placing,
  penColor,
  snapEnabled,
  darkMode,
  zoom,
  panX,
  panY,
  selectedNodeId,
  selectedWire,
  spaceDown,
  onViewportChange,
  onPlaceNode,
  onMoveNode,
  onCommitHistory,
  onToggleSwitch,
  onSetMomentary,
  onConnectWire,
  onDisconnectWire,
  onSelectNode,
  onSelectWire,
  onRenameNode,
  onSetBitsNode,
  onDeleteNode,
  onAddStroke,
  onDeleteStroke,
  onClearStrokes,
  onAddComment,
  onEditComment,
  onMoveComment,
  onDeleteComment,
  onCancelMode,
  onStatus,
  onCursorMove,
}: SchematicCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const theme = CANVAS_THEMES[darkMode ? "dark" : "light"];

  const [drag, setDrag] = useState<ActiveDrag | null>(null);
  const [wireDraft, setWireDraft] = useState<WireDraft | null>(null);
  const [hoverWorld, setHoverWorld] = useState<[number, number] | null>(null);
  const [hoverPortKey, setHoverPortKey] = useState<string | null>(null);
  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null);

  const nodeMap = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);

  const clearDraftOnEscape = useCallback(() => {
    setWireDraft(null);
    setDrag(null);
    setContextMenu(null);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        clearDraftOnEscape();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [clearDraftOnEscape]);

  // Close context menu on outside click
  useEffect(() => {
    if (!contextMenu) return;
    const close = () => setContextMenu(null);
    window.addEventListener("pointerdown", close);
    return () => window.removeEventListener("pointerdown", close);
  }, [contextMenu]);

  const toWorld = useCallback(
    (clientX: number, clientY: number): [number, number] => {
      const rect = containerRef.current?.getBoundingClientRect();
      if (!rect) return [0, 0];
      const sx = clientX - rect.left;
      const sy = clientY - rect.top;
      return [(sx - panX) / zoom, (sy - panY) / zoom];
    },
    [panX, panY, zoom]
  );

  // Wheel zoom at cursor (non-passive to prevent page scroll)
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const handleWheel = (e: WheelEvent) => {
      e.preventDefault();
      const rect = el.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
      const newZoom = Math.max(
        MIN_ZOOM,
        Math.min(MAX_ZOOM, Number((zoom * factor).toFixed(4)))
      );
      if (newZoom === zoom) return;
      const wx = (sx - panX) / zoom;
      const wy = (sy - panY) / zoom;
      onViewportChange(newZoom, sx - wx * newZoom, sy - wy * newZoom);
    };
    el.addEventListener("wheel", handleWheel, { passive: false });
    return () => el.removeEventListener("wheel", handleWheel);
  }, [zoom, panX, panY, onViewportChange]);

  // --- Hit Testing ---
  const portAt = useCallback(
    (
      wx: number,
      wy: number
    ):
      | { dir: "out"; node: CircuitNodeData; index: number; pos: [number, number] }
      | { dir: "in"; node: CircuitNodeData; index: number; pos: [number, number] }
      | null => {
      const hit = PORT_HIT / Math.min(zoom, 1.5);
      for (let i = nodes.length - 1; i >= 0; i--) {
        const node = nodes[i];
        const info = getNodePinInfo(node, library);
        for (let pin = 0; pin < info.nOutputs; pin++) {
          const [px, py] = outputPort(node, pin, library);
          if (Math.abs(px - wx) <= hit && Math.abs(py - wy) <= hit) {
            return { dir: "out", node, index: pin, pos: [px, py] };
          }
        }
        for (let slot = 0; slot < info.maxInputs; slot++) {
          const [px, py] = inputPort(node, slot, library);
          if (Math.abs(px - wx) <= hit && Math.abs(py - wy) <= hit) {
            return { dir: "in", node, index: slot, pos: [px, py] };
          }
        }
      }
      return null;
    },
    [nodes, library, zoom]
  );

  const nodeAt = useCallback(
    (wx: number, wy: number): CircuitNodeData | null => {
      for (let i = nodes.length - 1; i >= 0; i--) {
        const node = nodes[i];
        const [x0, y0, x1, y1] = nodeBox(node, library);
        if (
          wx >= node.x + x0 &&
          wx <= node.x + x1 &&
          wy >= node.y + y0 &&
          wy <= node.y + y1
        ) {
          return node;
        }
      }
      return null;
    },
    [nodes, library]
  );

  const nodeLabelAt = useCallback(
    (wx: number, wy: number): CircuitNodeData | null => {
      for (let i = nodes.length - 1; i >= 0; i--) {
        const node = nodes[i];
        const [w] = nodeSize(node, library);
        const ly = node.y + labelY(node, library);
        const cx = node.x + w / 2;
        if (wx >= cx - 44 && wx <= cx + 44 && wy >= ly - 10 && wy <= ly + 10) {
          return node;
        }
      }
      return null;
    },
    [nodes, library]
  );

  const getWirePoints = useCallback(
    (dst: CircuitNodeData, slot: number): [number, number][] => {
      const ref = dst.inputs[slot];
      if (!ref) return [];
      const src = nodeMap.get(ref[0]);
      if (!src) return [];
      const a = outputPort(src, ref[1], library);
      const b = inputPort(dst, slot, library);
      return orthPolyline(a, wirePaths[`${dst.id}:${slot}`], b, snapEnabled);
    },
    [nodeMap, library, wirePaths, snapEnabled]
  );

  const wireAt = useCallback(
    (wx: number, wy: number, tol = 9): [number, number] | null => {
      const wtol = tol / zoom;
      for (let i = nodes.length - 1; i >= 0; i--) {
        const dst = nodes[i];
        for (let slot = 0; slot < dst.inputs.length; slot++) {
          if (!dst.inputs[slot]) continue;
          const pts = getWirePoints(dst, slot);
          for (let j = 0; j < pts.length - 1; j++) {
            const d = pointToSegmentDist(
              wx,
              wy,
              pts[j][0],
              pts[j][1],
              pts[j + 1][0],
              pts[j + 1][1]
            );
            if (d <= wtol) return [dst.id, slot];
          }
        }
      }
      return null;
    },
    [nodes, getWirePoints, zoom]
  );

  const commentAt = useCallback(
    (wx: number, wy: number): CommentData | null => {
      for (let i = comments.length - 1; i >= 0; i--) {
        const c = comments[i];
        const { w, h } = commentDimensions(c.text);
        if (wx >= c.x && wx <= c.x + w && wy >= c.y && wy <= c.y + h) {
          return c;
        }
      }
      return null;
    },
    [comments]
  );

  const strokeAt = useCallback(
    (wx: number, wy: number, tol = 9): number | null => {
      const wtol = tol / zoom;
      for (let i = strokes.length - 1; i >= 0; i--) {
        const pts = strokes[i].points;
        if (pts.length === 1) {
          if (Math.hypot(wx - pts[0][0], wy - pts[0][1]) <= wtol) return i;
          continue;
        }
        for (let j = 0; j < pts.length - 1; j++) {
          if (
            pointToSegmentDist(
              wx,
              wy,
              pts[j][0],
              pts[j][1],
              pts[j + 1][0],
              pts[j + 1][1]
            ) <= wtol
          ) {
            return i;
          }
        }
      }
      return null;
    },
    [strokes, zoom]
  );

  const wireCursor = useCallback(
    (wx: number, wy: number): [number, number] => {
      const port = portAt(wx, wy);
      if (port && port.dir === "in") {
        return port.pos;
      }
      return snapPoint(wx, wy, snapEnabled);
    },
    [portAt, snapEnabled]
  );

  const finishWire = useCallback(
    (srcId: number, pin: number, dstId: number, slot: number, fullPath: [number, number][]) => {
      const simplified = simplifyOrth(fullPath);
      const waypoints = simplified.length > 2 ? simplified.slice(1, -1) : [];
      onConnectWire(srcId, pin, dstId, slot, waypoints);
    },
    [onConnectWire]
  );

  // --- Pointer Events ---
  const handlePointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    setContextMenu(null);

    // Middle mouse button -> pan
    if (e.button === 1) {
      e.preventDefault();
      e.currentTarget.setPointerCapture(e.pointerId);
      setDrag({
        mode: "pan",
        sx: e.clientX,
        sy: e.clientY,
        panX,
        panY,
      });
      return;
    }

    if (e.button !== 0) return;

    if (tool === "pan" || spaceDown) {
      e.currentTarget.setPointerCapture(e.pointerId);
      setDrag({
        mode: "pan",
        sx: e.clientX,
        sy: e.clientY,
        panX,
        panY,
      });
      return;
    }

    const [wx, wy] = toWorld(e.clientX, e.clientY);

    if (tool === "pen") {
      e.currentTarget.setPointerCapture(e.pointerId);
      setDrag({ mode: "pen", points: [[wx, wy]], color: penColor });
      return;
    }

    if (tool === "text") {
      const [sx, sy] = snapPoint(wx, wy, snapEnabled);
      onAddComment(sx, sy);
      return;
    }

    if (tool === "delete_link") {
      const hitWire = wireAt(wx, wy);
      if (hitWire) {
        onDisconnectWire(hitWire[0], hitWire[1]);
        return;
      }
      const hitPort = portAt(wx, wy);
      if (hitPort && hitPort.dir === "in" && hitPort.node.inputs[hitPort.index]) {
        onDisconnectWire(hitPort.node.id, hitPort.index);
      }
      return;
    }

    // Active click-through-grid wire draft
    if (wireDraft) {
      const port = portAt(wx, wy);
      if (port && port.dir === "in") {
        const fullPath = appendGridStep(wireDraft.path, port.pos);
        finishWire(wireDraft.srcId, wireDraft.pin, port.node.id, port.index, fullPath);
        setWireDraft(null);
        return;
      }
      const pt = wireCursor(wx, wy);
      setWireDraft({
        ...wireDraft,
        path: appendGridStep(wireDraft.path, pt),
        pos: pt,
      });
      return;
    }

    const port = portAt(wx, wy);
    const node = port ? null : nodeAt(wx, wy);
    const comment = port || node ? null : commentAt(wx, wy);

    if (placing && !port && !node && !comment) {
      const [w, h] = nodeSize({ kind: placing }, library);
      const [px, py] = snapPoint(wx - w / 2, wy - h / 2, snapEnabled);
      onPlaceNode(placing, px, py);
      return;
    }

    onSelectWire(null);
    onSelectNode(null);

    if (port && port.dir === "out") {
      e.currentTarget.setPointerCapture(e.pointerId);
      setDrag({
        mode: "wire",
        draft: {
          srcId: port.node.id,
          pin: port.index,
          path: [port.pos],
          pos: port.pos,
          pressPos: [wx, wy],
          moved: false,
        },
      });
      return;
    }

    if (port && port.dir === "in") {
      const ref = port.node.inputs[port.index];
      if (ref) {
        const src = nodeMap.get(ref[0]);
        onDisconnectWire(port.node.id, port.index, true);
        if (src) {
          const start = outputPort(src, ref[1], library);
          e.currentTarget.setPointerCapture(e.pointerId);
          setDrag({
            mode: "wire",
            draft: {
              srcId: src.id,
              pin: ref[1],
              path: [start],
              pos: start,
              pressPos: [wx, wy],
              moved: false,
            },
          });
        }
      }
      return;
    }

    if (node) {
      onSelectNode(node.id);
      if (node.kind === "MOMENTARY") {
        onSetMomentary(node.id, true);
      }
      e.currentTarget.setPointerCapture(e.pointerId);
      setDrag({
        mode: "move_node",
        nodeId: node.id,
        kind: node.kind,
        pressPos: [wx, wy],
        dx: wx - node.x,
        dy: wy - node.y,
        moved: false,
      });
      return;
    }

    if (comment) {
      e.currentTarget.setPointerCapture(e.pointerId);
      setDrag({
        mode: "move_comment",
        commentId: comment.id,
        dx: wx - comment.x,
        dy: wy - comment.y,
        moved: false,
      });
      return;
    }

    const hitWire = wireAt(wx, wy);
    if (hitWire) {
      onSelectWire(hitWire);
      onStatus("Link selected — press Delete or click Delete Link", true);
    } else {
      onStatus("", true);
    }
  };

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    onCursorMove(Math.round(wx), Math.round(wy));
    setHoverWorld([wx, wy]);

    if (!drag) {
      const p = portAt(wx, wy);
      setHoverPortKey(p ? `${p.dir}:${p.node.id}:${p.index}` : null);
      if (wireDraft) {
        setWireDraft((prev) => (prev ? { ...prev, pos: wireCursor(wx, wy) } : null));
      }
      return;
    }

    if (drag.mode === "pan") {
      onViewportChange(
        zoom,
        drag.panX + (e.clientX - drag.sx),
        drag.panY + (e.clientY - drag.sy)
      );
      return;
    }

    if (drag.mode === "pen") {
      const last = drag.points[drag.points.length - 1];
      if (Math.hypot(wx - last[0], wy - last[1]) >= 2 / zoom) {
        setDrag({ ...drag, points: [...drag.points, [wx, wy]] });
      }
      return;
    }

    if (drag.mode === "move_node") {
      const dist = Math.hypot(wx - drag.pressPos[0], wy - drag.pressPos[1]);
      if (!drag.moved && dist <= 5 / zoom) return;
      if (!drag.moved && drag.kind === "MOMENTARY") {
        onSetMomentary(drag.nodeId, false);
      }
      const [nx, ny] = snapPoint(wx - drag.dx, wy - drag.dy, snapEnabled);
      onMoveNode(drag.nodeId, nx, ny);
      if (!drag.moved) {
        setDrag({ ...drag, moved: true });
      }
      return;
    }

    if (drag.mode === "move_comment") {
      const [nx, ny] = snapPoint(wx - drag.dx, wy - drag.dy, snapEnabled);
      onMoveComment(drag.commentId, nx, ny);
      if (!drag.moved) {
        setDrag({ ...drag, moved: true });
      }
      return;
    }

    if (drag.mode === "wire") {
      const dist = Math.hypot(
        wx - drag.draft.pressPos[0],
        wy - drag.draft.pressPos[1]
      );
      const moved = drag.draft.moved || dist > 6 / zoom;
      const pt = wireCursor(wx, wy);
      setDrag({
        mode: "wire",
        draft: {
          ...drag.draft,
          moved,
          path: appendGridStep(drag.draft.path, pt),
          pos: pt,
        },
      });
    }
  };

  const handlePointerUp = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!drag) return;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    const current = drag;
    setDrag(null);

    if (current.mode === "pen") {
      const pts =
        current.points.length === 1
          ? [current.points[0], [current.points[0][0] + 0.5, current.points[0][1] + 0.5] as [number, number]]
          : current.points;
      onAddStroke({ points: pts, color: current.color });
      return;
    }

    if (current.mode === "wire") {
      if (current.draft.moved) {
        const port = portAt(wx, wy);
        if (port && port.dir === "in") {
          const fullPath = appendGridStep(current.draft.path, port.pos);
          finishWire(
            current.draft.srcId,
            current.draft.pin,
            port.node.id,
            port.index,
            fullPath
          );
        }
      } else {
        setWireDraft(current.draft);
        onStatus(
          "Routing wire: click grid corners to turn, click an input pin to finish (Esc cancels)",
          true
        );
      }
      return;
    }

    if (current.mode === "move_node") {
      if (current.kind === "MOMENTARY") {
        onSetMomentary(current.nodeId, false);
      } else if (!current.moved && current.kind === "SWITCH") {
        onToggleSwitch(current.nodeId);
      }
      if (current.moved) {
        onCommitHistory();
      }
      return;
    }

    if (current.mode === "move_comment" && current.moved) {
      onCommitHistory();
    }
  };

  const handleDoubleClick = (e: React.MouseEvent<SVGSVGElement>) => {
    if (tool !== "select" || wireDraft) return;
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    const comment = commentAt(wx, wy);
    if (comment) {
      onEditComment(comment.id);
      return;
    }
    const lblNode = nodeLabelAt(wx, wy);
    if (lblNode) {
      onRenameNode(lblNode.id);
      return;
    }
    const node = nodeAt(wx, wy);
    if (node && !isSwitchLike(node.kind)) {
      onRenameNode(node.id);
    }
  };

  const handleContextMenu = (e: React.MouseEvent<SVGSVGElement>) => {
    e.preventDefault();
    if (wireDraft) {
      setWireDraft(null);
      onStatus("", true);
      return;
    }
    if (placing) {
      onCancelMode();
      return;
    }

    const [wx, wy] = toWorld(e.clientX, e.clientY);
    const rect = containerRef.current?.getBoundingClientRect();
    const rawX = rect ? e.clientX - rect.left : e.clientX;
    const rawY = rect ? e.clientY - rect.top : e.clientY;
    const menuX = Math.max(8, Math.min(rawX, (rect?.width ?? 600) - 200));
    const menuY = Math.max(8, Math.min(rawY, (rect?.height ?? 400) - 140));

    const comment = commentAt(wx, wy);
    if (comment) {
      setContextMenu({
        x: menuX,
        y: menuY,
        items: [
          { label: "Edit Comment...", action: () => onEditComment(comment.id) },
          {
            label: "Delete Comment",
            danger: true,
            action: () => onDeleteComment(comment.id),
          },
        ],
      });
      return;
    }

    const sIdx = strokeAt(wx, wy);
    if (sIdx !== null) {
      setContextMenu({
        x: menuX,
        y: menuY,
        items: [
          {
            label: "Delete Stroke",
            danger: true,
            action: () => onDeleteStroke(sIdx),
          },
          {
            label: "Clear All Strokes",
            danger: true,
            action: () => onClearStrokes(),
          },
        ],
      });
      return;
    }

    if (tool !== "select") {
      onCancelMode();
      return;
    }

    const port = portAt(wx, wy);
    if (port && port.dir === "in" && port.node.inputs[port.index]) {
      onDisconnectWire(port.node.id, port.index);
      return;
    }

    const node = nodeAt(wx, wy);
    if (node) {
      onSelectNode(node.id);
      const items: ContextMenuState["items"] = [
        {
          label: `Rename '${node.name}'...`,
          action: () => onRenameNode(node.id),
        },
      ];
      if (isParametricKind(node.kind)) {
        items.push({
          label: `Set Bits (${node.bits ?? 1})...`,
          action: () => onSetBitsNode(node.id),
        });
      }
      items.push({
        label: "Delete Component",
        danger: true,
        action: () => onDeleteNode(node.id),
      });
      setContextMenu({ x: menuX, y: menuY, items });
      return;
    }

    const hitWire = wireAt(wx, wy);
    if (hitWire) {
      onSelectWire(hitWire);
      setContextMenu({
        x: menuX,
        y: menuY,
        items: [
          {
            label: "Delete Link",
            danger: true,
            action: () => onDisconnectWire(hitWire[0], hitWire[1]),
          },
        ],
      });
    }
  };

  // Determine canvas cursor
  const cursorClass = (() => {
    if (drag?.mode === "pan") return "cursor-grabbing";
    if (tool === "pan" || spaceDown) return "cursor-grab";
    if (tool === "pen") return "cursor-crosshair";
    if (tool === "text") return "cursor-text";
    if (tool === "delete_link") return "cursor-not-allowed";
    if (placing || wireDraft) return "cursor-crosshair";
    return "cursor-default";
  })();

  const activeWirePreview = useMemo(() => {
    const active = drag?.mode === "wire" ? drag.draft : wireDraft;
    if (!active) return null;
    return appendGridStep(active.path, active.pos);
  }, [drag, wireDraft]);

  // Placement ghost coordinates
  const ghostPlacement = useMemo(() => {
    if (!placing || !hoverWorld) return null;
    const [w, h] = nodeSize({ kind: placing }, library);
    const [x, y] = snapPoint(hoverWorld[0] - w / 2, hoverWorld[1] - h / 2, snapEnabled);
    return { x, y, w, h };
  }, [placing, hoverWorld, library, snapEnabled]);

  const minorGridId = darkMode ? "grid-minor-dark" : "grid-minor-light";
  const majorGridId = darkMode ? "grid-major-dark" : "grid-major-light";

  return (
    <div
      ref={containerRef}
      className="relative flex-1 h-full overflow-hidden"
      style={{ background: theme.bg }}
    >
      <svg
        className={`w-full h-full block touch-none ${cursorClass}`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerLeave={() => {
          setHoverWorld(null);
          setHoverPortKey(null);
        }}
        onDoubleClick={handleDoubleClick}
        onContextMenu={handleContextMenu}
      >
        <defs>
          <pattern
            id={minorGridId}
            width={GRID_SIZE}
            height={GRID_SIZE}
            patternUnits="userSpaceOnUse"
          >
            <path
              d={`M ${GRID_SIZE} 0 L 0 0 0 ${GRID_SIZE}`}
              fill="none"
              stroke={theme.gridMinor}
              strokeWidth={1 / Math.max(zoom, 0.5)}
            />
          </pattern>
          <pattern
            id={majorGridId}
            width={GRID_SIZE * 5}
            height={GRID_SIZE * 5}
            patternUnits="userSpaceOnUse"
          >
            <rect
              width={GRID_SIZE * 5}
              height={GRID_SIZE * 5}
              fill={`url(#${minorGridId})`}
            />
            <path
              d={`M ${GRID_SIZE * 5} 0 L 0 0 0 ${GRID_SIZE * 5}`}
              fill="none"
              stroke={theme.gridMajor}
              strokeWidth={1.1 / Math.max(zoom, 0.5)}
            />
          </pattern>
        </defs>

        <g transform={`translate(${panX}, ${panY}) scale(${zoom})`}>
          {/* Infinite Drafting Grid */}
          {snapEnabled && (
            <rect
              x={-10000}
              y={-10000}
              width={20000}
              height={20000}
              fill={`url(#${majorGridId})`}
            />
          )}

          {/* Origin crosshairs subtle reference */}
          <line
            x1={-16}
            y1={0}
            x2={16}
            y2={0}
            stroke={theme.gridMajor}
            strokeWidth={1.2}
          />
          <line
            x1={0}
            y1={-16}
            x2={0}
            y2={16}
            stroke={theme.gridMajor}
            strokeWidth={1.2}
          />

          {/* Wires (underneath components) */}
          {nodes.map((dst) =>
            dst.inputs.map((ref, slot) => {
              if (!ref) return null;
              const pts = getWirePoints(dst, slot);
              if (pts.length < 2) return null;
              const isHigh = Boolean(values[ref[0]]?.[ref[1]]);
              const isSelected =
                selectedWire?.[0] === dst.id && selectedWire?.[1] === slot;
              const pointsAttr = pts.map(([x, y]) => `${x},${y}`).join(" ");
              return (
                <g key={`wire-${dst.id}-${slot}`}>
                  {isSelected && (
                    <polyline
                      points={pointsAttr}
                      fill="none"
                      stroke={theme.wireSel}
                      strokeWidth={6}
                      strokeLinejoin="miter"
                      strokeLinecap="round"
                    />
                  )}
                  <polyline
                    points={pointsAttr}
                    fill="none"
                    stroke={isHigh ? theme.wireOn : theme.wireOff}
                    strokeWidth={isHigh ? 2.6 : 2}
                    strokeLinejoin="miter"
                    strokeLinecap="round"
                  />
                </g>
              );
            })
          )}

          {/* Active wire drafting preview */}
          {activeWirePreview && activeWirePreview.length >= 2 && (
            <g>
              <polyline
                points={activeWirePreview.map(([x, y]) => `${x},${y}`).join(" ")}
                fill="none"
                stroke={theme.wireDraft}
                strokeWidth={2.2}
                strokeDasharray="6 4"
                strokeLinejoin="miter"
              />
              {activeWirePreview.slice(1, -1).map(([wx, wy], idx) => (
                <circle
                  key={`corner-${idx}`}
                  cx={wx}
                  cy={wy}
                  r={3.2}
                  fill={theme.wireDraft}
                />
              ))}
            </g>
          )}

          {/* Placement ghost preview */}
          {ghostPlacement && placing && (
            <g
              transform={`translate(${ghostPlacement.x}, ${ghostPlacement.y})`}
              opacity={0.75}
              pointerEvents="none"
            >
              <rect
                x={0}
                y={0}
                width={ghostPlacement.w}
                height={ghostPlacement.h}
                rx={4}
                fill={theme.ghostTint}
                stroke={theme.selectBox}
                strokeWidth={1.5}
                strokeDasharray="5 3"
              />
              <text
                x={ghostPlacement.w / 2}
                y={ghostPlacement.h / 2 + 4}
                textAnchor="middle"
                fontSize={10}
                fontWeight={600}
                fill={theme.selectBox}
                fontFamily="var(--font-mono)"
              >
                {placing}
              </text>
            </g>
          )}

          {/* Circuit Nodes */}
          {nodes.map((node) => {
            const info = getNodePinInfo(node, library);
            const [w, h] = nodeSize(node, library);
            const [bx0, by0, bx1, by1] = nodeBox(node, library);
            const nodeVals = values[node.id] ?? [];
            const isSelected = selectedNodeId === node.id;

            return (
              <g key={node.id}>
                <g transform={`translate(${node.x}, ${node.y})`}>
                  {/* SWITCH */}
                  {info.style === "switch" && (
                    <>
                      <rect
                        x={0}
                        y={0}
                        width={w}
                        height={h}
                        rx={4}
                        fill={node.state ? theme.switchOn : theme.switchOff}
                        stroke={node.state ? theme.wireOn : theme.ink}
                        strokeWidth={2}
                      />
                      <text
                        x={w / 2}
                        y={h / 2 + 6}
                        textAnchor="middle"
                        fontSize={18}
                        fontWeight={700}
                        fontFamily="var(--font-mono)"
                        fill={
                          node.state ? theme.switchTextOn : theme.switchTextOff
                        }
                      >
                        {node.state ? "1" : "0"}
                      </text>
                    </>
                  )}

                  {/* MOMENTARY PUSH-BUTTON */}
                  {info.style === "momentary" && (
                    <>
                      <rect
                        x={0}
                        y={0}
                        width={w}
                        height={h}
                        rx={4}
                        fill={theme.switchOff}
                        stroke={theme.ink}
                        strokeWidth={2}
                      />
                      <circle
                        cx={w / 2}
                        cy={h / 2}
                        r={13}
                        fill={node.state ? theme.switchOn : theme.lampOff}
                        stroke={node.state ? theme.wireOn : theme.ink}
                        strokeWidth={1.8}
                      />
                      <text
                        x={w / 2}
                        y={h / 2 + 4}
                        textAnchor="middle"
                        fontSize={12}
                        fontWeight={700}
                        fontFamily="var(--font-mono)"
                        fill={
                          node.state ? theme.switchTextOn : theme.switchTextOff
                        }
                      >
                        {node.state ? "1" : "0"}
                      </text>
                    </>
                  )}

                  {/* LAMP */}
                  {info.style === "lamp" && (
                    <>
                      {nodeVals[0] && (
                        <circle
                          cx={w / 2}
                          cy={h / 2}
                          r={w / 2 + 6}
                          fill={theme.lampGlow}
                        />
                      )}
                      <circle
                        cx={w / 2}
                        cy={h / 2}
                        r={w / 2}
                        fill={nodeVals[0] ? theme.lampOn : theme.lampOff}
                        stroke={theme.ink}
                        strokeWidth={2}
                      />
                      <circle
                        cx={w / 2 - 5}
                        cy={h / 2 - 5}
                        r={4}
                        fill="#ffffff"
                        opacity={nodeVals[0] ? 0.55 : 0.18}
                      />
                    </>
                  )}

                  {/* 7-SEGMENT DISPLAY */}
                  {info.style === "sevenseg" && (
                    <>
                      <rect
                        x={0}
                        y={0}
                        width={SEVENSEG_SIZE[0]}
                        height={SEVENSEG_SIZE[1]}
                        rx={4}
                        fill={theme.segBox}
                        stroke={theme.ink}
                        strokeWidth={2}
                      />
                      {info.inputNames.map((label, slot) => (
                        <text
                          key={label}
                          x={10}
                          y={SEVENSEG_PIN_PITCH * (slot + 1) + 3.5}
                          fontSize={10}
                          fontWeight={700}
                          fontFamily="var(--font-mono)"
                          fill={theme.ink}
                        >
                          {label}
                        </text>
                      ))}
                      <rect
                        x={30}
                        y={12}
                        width={80}
                        height={136}
                        rx={3}
                        fill={theme.segScreen}
                        stroke={theme.ink}
                        strokeWidth={1}
                        strokeOpacity={0.4}
                      />
                      <g transform="translate(30, 12)">
                        {SEVENSEG_POLYS.map((seg, idx) => {
                          const lit = Boolean(nodeVals[idx]);
                          return (
                            <g key={seg.label}>
                              <polygon
                                points={seg.pts
                                  .map(([x, y]) => `${x},${y}`)
                                  .join(" ")}
                                fill={lit ? theme.segOn : theme.segOff}
                              />
                              <text
                                x={seg.center[0]}
                                y={seg.center[1] + 2.5}
                                textAnchor="middle"
                                fontSize={7}
                                fontWeight={700}
                                fontFamily="var(--font-mono)"
                                fill={
                                  lit ? theme.segLabelOn : theme.segLabelOff
                                }
                              >
                                {seg.label}
                              </text>
                            </g>
                          );
                        })}
                      </g>
                    </>
                  )}

                  {/* IC (PARAMETRIC OR CUSTOM GATE) */}
                  {info.style === "ic" && (() => {
                    const rows = Math.max(info.maxInputs, info.nOutputs, 1);
                    return (
                      <>
                        <rect
                          x={0}
                          y={0}
                          width={w}
                          height={h}
                          rx={3}
                          fill={theme.icFill}
                          stroke={theme.ink}
                          strokeWidth={2}
                        />
                        <rect
                          x={1}
                          y={1}
                          width={w - 2}
                          height={TITLE_ROW - 1}
                          rx={2}
                          fill={theme.icHeaderFill}
                        />
                        <line
                          x1={0}
                          y1={TITLE_ROW}
                          x2={w}
                          y2={TITLE_ROW}
                          stroke={theme.ink}
                          strokeWidth={1.2}
                        />
                        <text
                          x={w / 2}
                          y={TITLE_ROW / 2 + 3.5}
                          textAnchor="middle"
                          fontSize={10}
                          fontWeight={700}
                          fontFamily="var(--font-mono)"
                          fill={theme.ink}
                        >
                          {icTitle({ kind: node.kind, bits: info.bits })}
                        </text>
                        {info.inputNames.map((pinLabel, slot) => (
                          <text
                            key={`in-${slot}-${pinLabel}`}
                            x={9}
                            y={icPinY(info.maxInputs, rows, slot) + 3.5}
                            fontSize={9.5}
                            fontFamily="var(--font-mono)"
                            fill={theme.ink}
                          >
                            {pinLabel}
                          </text>
                        ))}
                        {info.outputNames.map((pinLabel, pin) => (
                          <text
                            key={`out-${pin}-${pinLabel}`}
                            x={w - 9}
                            y={icPinY(info.nOutputs, rows, pin) + 3.5}
                            textAnchor="end"
                            fontSize={9.5}
                            fontFamily="var(--font-mono)"
                            fill={theme.ink}
                          >
                            {pinLabel}
                          </text>
                        ))}
                      </>
                    );
                  })()}

                  {/* BASIC / COMPOUND LOGIC GATE */}
                  {info.style === "gate" && (() => {
                    const geom = getGateSvgGeometry(node.kind);
                    return (
                      <>
                        {geom.leads.map((lead, idx) => (
                          <line
                            key={idx}
                            x1={lead.x1}
                            y1={lead.y1}
                            x2={lead.x2}
                            y2={lead.y2}
                            stroke={theme.ink}
                            strokeWidth={2.1}
                            strokeLinecap="round"
                          />
                        ))}
                        <path
                          d={geom.bodyPath}
                          fill={theme.gateFill}
                          stroke={theme.ink}
                          strokeWidth={2.1}
                          strokeLinejoin="round"
                        />
                        {geom.backArcPath && (
                          <path
                            d={geom.backArcPath}
                            fill="none"
                            stroke={theme.ink}
                            strokeWidth={2.1}
                            strokeLinecap="round"
                          />
                        )}
                        {geom.bubble && (
                          <ellipse
                            cx={geom.bubble.cx}
                            cy={geom.bubble.cy}
                            rx={geom.bubble.rx}
                            ry={geom.bubble.ry}
                            fill={theme.gateFill}
                            stroke={theme.ink}
                            strokeWidth={2.1}
                          />
                        )}
                      </>
                    );
                  })()}

                  {/* Selection Box */}
                  {isSelected && (
                    <rect
                      x={bx0 - 5}
                      y={by0 - 5}
                      width={bx1 - bx0 + 10}
                      height={by1 - by0 + 10}
                      rx={4}
                      fill="none"
                      stroke={theme.selectBox}
                      strokeWidth={1.6}
                      strokeDasharray="5 3"
                    />
                  )}

                  {/* Component Name Label */}
                  <text
                    x={w / 2}
                    y={labelY(node, library)}
                    textAnchor="middle"
                    fontSize={10.5}
                    fontWeight={500}
                    fontFamily="var(--font-mono)"
                    fill={theme.muted}
                  >
                    {node.name}
                  </text>
                </g>

                {/* Output Pins */}
                {Array.from({ length: info.nOutputs }, (_, pin) => {
                  const [px, py] = outputPort(node, pin, library);
                  const isOn = Boolean(nodeVals[pin]);
                  const hovered = hoverPortKey === `out:${node.id}:${pin}`;
                  return (
                    <g key={`out-dot-${node.id}-${pin}`}>
                      {hovered && (
                        <circle
                          cx={px}
                          cy={py}
                          r={8}
                          fill={theme.selectBox}
                          opacity={0.22}
                        />
                      )}
                      <circle
                        cx={px}
                        cy={py}
                        r={hovered ? 5.2 : 4.2}
                        fill={isOn ? theme.wireOn : theme.dotOff}
                        stroke={hovered ? theme.selectBox : theme.ink}
                        strokeWidth={1.6}
                      />
                    </g>
                  );
                })}

                {/* Input Pins */}
                {Array.from({ length: info.maxInputs }, (_, slot) => {
                  const [px, py] = inputPort(node, slot, library);
                  const ref = node.inputs[slot];
                  const isOn = Boolean(ref && values[ref[0]]?.[ref[1]]);
                  const hovered = hoverPortKey === `in:${node.id}:${slot}`;
                  return (
                    <g key={`in-dot-${node.id}-${slot}`}>
                      {hovered && (
                        <circle
                          cx={px}
                          cy={py}
                          r={8}
                          fill={theme.selectBox}
                          opacity={0.22}
                        />
                      )}
                      <circle
                        cx={px}
                        cy={py}
                        r={hovered ? 5.2 : 4.2}
                        fill={isOn ? theme.wireOn : theme.dotOff}
                        stroke={hovered ? theme.selectBox : theme.ink}
                        strokeWidth={1.6}
                      />
                    </g>
                  );
                })}
              </g>
            );
          })}

          {/* Text Comments */}
          {comments.map((comment) => {
            const { w, h, lines } = commentDimensions(comment.text);
            return (
              <g
                key={`comment-${comment.id}`}
                transform={`translate(${comment.x}, ${comment.y})`}
              >
                <rect
                  x={0}
                  y={0}
                  width={w}
                  height={h}
                  rx={3}
                  fill={theme.commentBg}
                  stroke={theme.commentBorder}
                  strokeWidth={1.2}
                />
                {lines.map((line, i) => (
                  <text
                    key={i}
                    x={10}
                    y={19 + i * 16}
                    fontSize={11.5}
                    fill={theme.commentText}
                    fontFamily="var(--font-sans)"
                  >
                    {line}
                  </text>
                ))}
              </g>
            );
          })}

          {/* Freehand Pen Strokes */}
          {strokes.map((stroke, idx) =>
            stroke.points.length >= 2 ? (
              <polyline
                key={`stroke-${idx}`}
                points={stroke.points.map(([x, y]) => `${x},${y}`).join(" ")}
                fill="none"
                stroke={stroke.color || theme.ink}
                strokeWidth={2.2}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            ) : null
          )}

          {/* Live pen stroke in progress */}
          {drag?.mode === "pen" && drag.points.length >= 2 && (
            <polyline
              points={drag.points.map(([x, y]) => `${x},${y}`).join(" ")}
              fill="none"
              stroke={drag.color || theme.ink}
              strokeWidth={2.2}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
        </g>
      </svg>

      {/* Right-click Context Menu */}
      {contextMenu && (
        <div
          className="absolute z-40 min-w-[180px] rounded-md border py-1 shadow-lg text-xs"
          style={{
            left: contextMenu.x,
            top: contextMenu.y,
            background: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-primary)",
          }}
          onPointerDown={(e) => e.stopPropagation()}
        >
          {contextMenu.items.map((item, idx) => (
            <button
              key={idx}
              type="button"
              className="w-full px-3 py-1.5 text-left transition-colors hover:bg-[var(--bg-hover)]"
              style={{
                color: item.danger ? "var(--text-err)" : "var(--text-primary)",
              }}
              onClick={() => {
                setContextMenu(null);
                item.action();
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
