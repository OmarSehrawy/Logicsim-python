import { Workbench } from "@/components/workbench/Workbench";
import { getCircuitById, listCustomComponents } from "@/lib/server/db";

export const dynamic = "force-dynamic";

export default function HomePage() {
  const initialCircuit = getCircuitById("tpl-half-adder");
  const initialLibrary = listCustomComponents();

  return (
    <Workbench
      initialCircuit={initialCircuit}
      initialLibrary={initialLibrary}
    />
  );
}
