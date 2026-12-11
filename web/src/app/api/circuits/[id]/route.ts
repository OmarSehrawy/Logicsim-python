import { NextResponse } from "next/server";
import { normalizeCircuit } from "@/lib/logic/engine";
import {
  deleteCircuit,
  getCircuitById,
  listCustomComponents,
  updateCircuit,
  upsertCustomComponent,
} from "@/lib/server/db";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const circuit = getCircuitById(id);
    if (!circuit) {
      return NextResponse.json({ error: "Circuit not found" }, { status: 404 });
    }
    return NextResponse.json({ circuit });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to load circuit" },
      { status: 500 }
    );
  }
}

export async function PUT(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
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

    const result = updateCircuit(id, {
      title: body.title,
      description: body.description,
      data: circuit,
    });

    if (result.status === "not_found") {
      return NextResponse.json({ error: "Circuit not found" }, { status: 404 });
    }
    if (result.status === "template") {
      return NextResponse.json(
        { error: "Starter templates are read-only. Save as a new copy instead." },
        { status: 403 }
      );
    }

    return NextResponse.json({ circuit: result.circuit });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to update circuit" },
      { status: 400 }
    );
  }
}

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const result = deleteCircuit(id);
    if (result === "not_found") {
      return NextResponse.json({ error: "Circuit not found" }, { status: 404 });
    }
    if (result === "template") {
      return NextResponse.json(
        { error: "Starter templates cannot be deleted" },
        { status: 403 }
      );
    }
    return NextResponse.json({ deleted: true, id });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to delete circuit" },
      { status: 500 }
    );
  }
}
