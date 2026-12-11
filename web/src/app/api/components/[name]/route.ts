import { NextResponse } from "next/server";
import { deleteCustomComponent } from "@/lib/server/db";

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ name: string }> }
) {
  try {
    const { name } = await params;
    const decoded = decodeURIComponent(name);
    const removed = deleteCustomComponent(decoded);
    if (!removed) {
      return NextResponse.json(
        { error: `Custom component '${decoded}' not found` },
        { status: 404 }
      );
    }
    return NextResponse.json({ deleted: true, name: decoded });
  } catch (error) {
    return NextResponse.json(
      {
        error:
          error instanceof Error ? error.message : "Failed to delete component",
      },
      { status: 500 }
    );
  }
}
