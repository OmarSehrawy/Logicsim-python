import { NextResponse } from "next/server";
import { normalizeCircuit } from "@/lib/logic/engine";
import {
  createCircuit,
  listCircuits,
  listCustomComponents,
  upsertCustomComponent,
} from "@/lib/server/db";

export async function GET() {
  try {
    const circuits = listCircuits();
    return NextResponse.json({ circuits });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to list circuits" },
      { status: 500 }
    );
  }
}

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as {
      title?: string;
      description?: string;
      data?: unknown;
    };

    const existingLib = listCustomComponents();
    const { circuit } = normalizeCircuit(body.data, existingLib);

    if (circuit.components) {
      for (const def of Object.values(circuit.components)) {
        if (!(def.name in existingLib)) {
          upsertCustomComponent(def);
        }
      }
    }

    const saved = createCircuit({
      title: body.title ?? "Untitled Circuit",
      description: body.description ?? "",
      data: circuit,
    });

    return NextResponse.json({ circuit: saved }, { status: 201 });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Invalid circuit payload" },
      { status: 400 }
    );
  }
}
