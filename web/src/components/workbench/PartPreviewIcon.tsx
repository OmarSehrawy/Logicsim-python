"use client";

import { GATE_KINDS } from "@/lib/logic/types";

export function PartPreviewIcon({ kind }: { kind: string }) {
  if (kind === "SWITCH") {
    return (
      <svg width="22" height="16" viewBox="0 0 22 16" className="shrink-0">
        <rect
          x="2"
          y="2"
          width="14"
          height="12"
          rx="1.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.4"
        />
        <text
          x="9"
          y="11"
          textAnchor="middle"
          fontSize="8.5"
          fontWeight="700"
          fill="currentColor"
          fontFamily="var(--font-mono)"
        >
          1
        </text>
        <line x1="16" y1="8" x2="20" y2="8" stroke="currentColor" strokeWidth="1.4" />
      </svg>
    );
  }
  if (kind === "MOMENTARY") {
    return (
      <svg width="22" height="16" viewBox="0 0 22 16" className="shrink-0">
        <rect
          x="2"
          y="2"
          width="14"
          height="12"
          rx="1.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.4"
        />
        <circle
          cx="9"
          cy="8"
          r="3.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.3"
        />
        <line x1="16" y1="8" x2="20" y2="8" stroke="currentColor" strokeWidth="1.4" />
      </svg>
    );
  }
  if (kind === "LAMP") {
    return (
      <svg width="22" height="16" viewBox="0 0 22 16" className="shrink-0">
        <line x1="2" y1="8" x2="6" y2="8" stroke="currentColor" strokeWidth="1.4" />
        <circle
          cx="12"
          cy="8"
          r="5.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.4"
        />
        <circle cx="12" cy="8" r="2" fill="currentColor" opacity="0.4" />
      </svg>
    );
  }
  if (kind === "7-SEGMENT") {
    return (
      <svg width="22" height="16" viewBox="0 0 22 16" className="shrink-0">
        <rect
          x="5"
          y="1.5"
          width="12"
          height="13"
          rx="1.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.3"
        />
        <path
          d="M8.5 4.2 H13.5 M8.5 8 H13.5 M8.5 11.8 H13.5 M13.8 4.8 V7.4 M13.8 8.6 V11.2 M8.2 4.8 V7.4 M8.2 8.6 V11.2"
          stroke="currentColor"
          strokeWidth="1.2"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  if (GATE_KINDS.has(kind)) {
    const inverted =
      kind === "NAND" || kind === "NOR" || kind === "XNOR" || kind === "NOT";
    return (
      <svg width="22" height="16" viewBox="0 0 22 16" className="shrink-0">
        {kind === "NOT" ? (
          <>
            <line x1="1" y1="8" x2="5" y2="8" stroke="currentColor" strokeWidth="1.3" />
            <polygon
              points="5,3 5,13 15,8"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.3"
            />
          </>
        ) : kind === "AND" || kind === "NAND" ? (
          <>
            <line x1="1" y1="5" x2="5" y2="5" stroke="currentColor" strokeWidth="1.3" />
            <line x1="1" y1="11" x2="5" y2="11" stroke="currentColor" strokeWidth="1.3" />
            <path
              d="M5 3 H10 C15 3 15 13 10 13 H5 Z"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.3"
            />
          </>
        ) : (
          <>
            <line x1="1" y1="5" x2="6" y2="5" stroke="currentColor" strokeWidth="1.3" />
            <line x1="1" y1="11" x2="6" y2="11" stroke="currentColor" strokeWidth="1.3" />
            {(kind === "XOR" || kind === "XNOR") && (
              <path
                d="M3.2 3 C5.2 6 5.2 10 3.2 13"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.2"
              />
            )}
            <path
              d="M5.5 3 C7.5 6 7.5 10 5.5 13 H9 C12.5 13 14.8 10.2 15.8 8 C14.8 5.8 12.5 3 9 3 Z"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.3"
            />
          </>
        )}
        {inverted ? (
          <>
            <circle
              cx="17.2"
              cy="8"
              r="1.6"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.2"
            />
            <line x1="18.8" y1="8" x2="21" y2="8" stroke="currentColor" strokeWidth="1.3" />
          </>
        ) : (
          <line x1="15.6" y1="8" x2="21" y2="8" stroke="currentColor" strokeWidth="1.3" />
        )}
      </svg>
    );
  }

  // IC / Parametric / Custom Gate
  return (
    <svg width="22" height="16" viewBox="0 0 22 16" className="shrink-0">
      <rect
        x="4.5"
        y="2"
        width="13"
        height="12"
        rx="1.2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
      />
      <line x1="4.5" y1="5.2" x2="17.5" y2="5.2" stroke="currentColor" strokeWidth="1" />
      <line x1="1.5" y1="7.5" x2="4.5" y2="7.5" stroke="currentColor" strokeWidth="1.2" />
      <line x1="1.5" y1="11" x2="4.5" y2="11" stroke="currentColor" strokeWidth="1.2" />
      <line x1="17.5" y1="7.5" x2="20.5" y2="7.5" stroke="currentColor" strokeWidth="1.2" />
      <line x1="17.5" y1="11" x2="20.5" y2="11" stroke="currentColor" strokeWidth="1.2" />
    </svg>
  );
}
