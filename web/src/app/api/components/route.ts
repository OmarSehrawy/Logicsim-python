import { NextResponse } from "next/server";
import { createCustomGateDefinition } from "@/lib/logic/engine";
import type { CircuitNodeData, CustomGateDefinition } from "@/lib/logic/types";
import { listCustomComponents, upsertCustomComponent } from "@/lib/server/db";

export async function GET() {
  try {
    const components = listCustomComponents();
    return NextResponse.json({ components });
  } catch (error) {
    return NextResponse.json(
      {
        error:
          error instanceof Error ? error.message : "Failed to load components",
      },
      { status: 500 }
    );
  }
}

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as {
      name?: string;
      category?: string;
      nodes?: CircuitNodeData[];
      definition?: CustomGateDefinition;
    };

    const existingLib = listCustomComponents();
    let definition: CustomGateDefinition;

    if (body.definition) {
      definition = body.definition;
    } else {
      definition = createCustomGateDefinition(
        body.name ?? "",
        body.category ?? "Custom",
        body.nodes ?? [],
        existingLib
      );
    }

    const saved = upsertCustomComponent(definition);
    return NextResponse.json({ component: saved }, { status: 201 });
  } catch (error) {
    return NextResponse.json(
      {
        error:
          error instanceof Error ? error.message : "Invalid component definition",
      },
      { status: 400 }
    );
  }
}
