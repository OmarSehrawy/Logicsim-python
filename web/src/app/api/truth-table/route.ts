import { NextResponse } from "next/server";
import { computeTruthTable, normalizeCircuit } from "@/lib/logic/engine";
import { listCustomComponents } from "@/lib/server/db";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { data?: unknown; maxInputs?: number };
    const existingLib = listCustomComponents();
    const { circuit, mergedLibrary } = normalizeCircuit(
      body.data ?? body,
      existingLib
    );
    const maxInputs =
      typeof body.maxInputs === "number"
        ? Math.min(10, Math.max(1, Math.floor(body.maxInputs)))
        : 10;
    const table = computeTruthTable(circuit.nodes, mergedLibrary, maxInputs);
    return NextResponse.json(table);
  } catch (error) {
    return NextResponse.json(
      {
        error:
          error instanceof Error
            ? error.message
            : "Truth table generation failed",
      },
      { status: 400 }
    );
  }
}
