import { NextResponse } from "next/server";
import { evaluateCircuit, normalizeCircuit } from "@/lib/logic/engine";
import { listCustomComponents } from "@/lib/server/db";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { data?: unknown };
    const existingLib = listCustomComponents();
    const { circuit, mergedLibrary } = normalizeCircuit(
      body.data ?? body,
      existingLib
    );
    const values = evaluateCircuit(circuit.nodes, mergedLibrary);
    return NextResponse.json({ values });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Simulation failed" },
      { status: 400 }
    );
  }
}
