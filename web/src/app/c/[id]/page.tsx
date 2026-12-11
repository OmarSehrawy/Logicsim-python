import Link from "next/link";
import { Workbench } from "@/components/workbench/Workbench";
import { getCircuitById, listCustomComponents } from "@/lib/server/db";

export const dynamic = "force-dynamic";

export default async function SharedCircuitPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const circuit = getCircuitById(id);
  const library = listCustomComponents();

  if (!circuit) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6">
        <div
          className="max-w-md w-full rounded-lg border p-6 space-y-4 text-center"
          style={{
            background: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
          }}
        >
          <div className="text-xs font-mono" style={{ color: "var(--text-secondary)" }}>
            404 · /c/{id}
          </div>
          <h1 className="text-lg font-semibold">Circuit not found</h1>
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            This circuit link may have been deleted or never saved.
          </p>
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded px-4 py-2 text-xs font-medium text-white"
            style={{ background: "var(--text-accent)" }}
          >
            Open LogicSim Workbench
          </Link>
        </div>
      </main>
    );
  }

  return <Workbench initialCircuit={circuit} initialLibrary={library} />;
}
