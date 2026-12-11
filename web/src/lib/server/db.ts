import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { STARTER_TEMPLATES } from "@/lib/logic/templates";
import type {
  CircuitRecord,
  CircuitSummary,
  ComponentLibrary,
  CustomGateDefinition,
  SerializedCircuit,
} from "@/lib/logic/types";

const DATA_DIR = path.join(process.cwd(), "data");
const DB_PATH = path.join(DATA_DIR, "logicsim.db");

declare global {
  var __logicsimDb: DatabaseSync | undefined;
}

function initDb(): DatabaseSync {
  if (!fs.existsSync(DATA_DIR)) {
    fs.mkdirSync(DATA_DIR, { recursive: true });
  }
  const db = new DatabaseSync(DB_PATH);
  db.exec("PRAGMA journal_mode = WAL;");
  db.exec(`
    CREATE TABLE IF NOT EXISTS circuits (
      id TEXT PRIMARY KEY,
      title TEXT NOT NULL,
      description TEXT NOT NULL DEFAULT '',
      data_json TEXT NOT NULL,
      is_template INTEGER NOT NULL DEFAULT 0,
      node_count INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS custom_components (
      name TEXT PRIMARY KEY,
      category TEXT NOT NULL,
      definition_json TEXT NOT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
  `);

  const now = new Date().toISOString();
  const insertTemplate = db.prepare(`
    INSERT OR IGNORE INTO circuits
      (id, title, description, data_json, is_template, node_count, created_at, updated_at)
    VALUES
      (?, ?, ?, ?, 1, ?, ?, ?)
  `);

  for (const tpl of STARTER_TEMPLATES) {
    insertTemplate.run(
      tpl.id,
      tpl.title,
      tpl.description,
      JSON.stringify(tpl.data),
      tpl.data.nodes.length,
      now,
      now
    );
  }

  return db;
}

export function getDb(): DatabaseSync {
  if (!globalThis.__logicsimDb) {
    globalThis.__logicsimDb = initDb();
  }
  return globalThis.__logicsimDb;
}

function generateShortId(): string {
  return crypto.randomBytes(6).toString("base64url").slice(0, 8);
}

interface CircuitRow {
  id: string;
  title: string;
  description: string;
  data_json?: string;
  is_template: number;
  node_count: number;
  created_at: string;
  updated_at: string;
}

function mapSummary(row: CircuitRow): CircuitSummary {
  return {
    id: row.id,
    title: row.title,
    description: row.description,
    isTemplate: Boolean(row.is_template),
    nodeCount: row.node_count,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

export function listCircuits(): CircuitSummary[] {
  const db = getDb();
  const rows = db
    .prepare(
      `SELECT id, title, description, is_template, node_count, created_at, updated_at
       FROM circuits
       ORDER BY is_template ASC, updated_at DESC`
    )
    .all() as unknown as CircuitRow[];
  return rows.map(mapSummary);
}

export function getCircuitById(id: string): CircuitRecord | null {
  const db = getDb();
  const row = db
    .prepare(
      `SELECT id, title, description, data_json, is_template, node_count, created_at, updated_at
       FROM circuits
       WHERE id = ?`
    )
    .get(id) as unknown as CircuitRow | undefined;
  if (!row || !row.data_json) return null;
  return {
    ...mapSummary(row),
    data: JSON.parse(row.data_json) as SerializedCircuit,
  };
}

export function createCircuit(input: {
  title: string;
  description?: string;
  data: SerializedCircuit;
}): CircuitRecord {
  const db = getDb();
  const id = generateShortId();
  const now = new Date().toISOString();
  const title = input.title.trim() || "Untitled Circuit";
  const description = (input.description ?? "").trim();
  const nodeCount = input.data.nodes.length;

  db.prepare(
    `INSERT INTO circuits
      (id, title, description, data_json, is_template, node_count, created_at, updated_at)
     VALUES (?, ?, ?, ?, 0, ?, ?, ?)`
  ).run(
    id,
    title,
    description,
    JSON.stringify(input.data),
    nodeCount,
    now,
    now
  );

  return {
    id,
    title,
    description,
    isTemplate: false,
    nodeCount,
    createdAt: now,
    updatedAt: now,
    data: input.data,
  };
}

export function updateCircuit(
  id: string,
  input: {
    title?: string;
    description?: string;
    data: SerializedCircuit;
  }
): { status: "ok"; circuit: CircuitRecord } | { status: "not_found" } | { status: "template" } {
  const existing = getCircuitById(id);
  if (!existing) return { status: "not_found" };
  if (existing.isTemplate) return { status: "template" };

  const db = getDb();
  const now = new Date().toISOString();
  const title = input.title?.trim() || existing.title;
  const description =
    input.description !== undefined ? input.description.trim() : existing.description;
  const nodeCount = input.data.nodes.length;

  db.prepare(
    `UPDATE circuits
     SET title = ?, description = ?, data_json = ?, node_count = ?, updated_at = ?
     WHERE id = ? AND is_template = 0`
  ).run(title, description, JSON.stringify(input.data), nodeCount, now, id);

  return {
    status: "ok",
    circuit: {
      ...existing,
      title,
      description,
      nodeCount,
      updatedAt: now,
      data: input.data,
    },
  };
}

export function deleteCircuit(
  id: string
): "deleted" | "not_found" | "template" {
  const existing = getCircuitById(id);
  if (!existing) return "not_found";
  if (existing.isTemplate) return "template";
  const db = getDb();
  db.prepare("DELETE FROM circuits WHERE id = ? AND is_template = 0").run(id);
  return "deleted";
}

interface ComponentRow {
  name: string;
  category: string;
  definition_json: string;
}

export function listCustomComponents(): ComponentLibrary {
  const db = getDb();
  const rows = db
    .prepare(
      `SELECT name, category, definition_json
       FROM custom_components
       ORDER BY LOWER(name) ASC`
    )
    .all() as unknown as ComponentRow[];
  const lib: ComponentLibrary = {};
  for (const row of rows) {
    lib[row.name] = JSON.parse(row.definition_json) as CustomGateDefinition;
  }
  return lib;
}

export function upsertCustomComponent(
  definition: CustomGateDefinition
): CustomGateDefinition {
  const db = getDb();
  const now = new Date().toISOString();
  db.prepare(
    `INSERT INTO custom_components (name, category, definition_json, created_at, updated_at)
     VALUES (?, ?, ?, ?, ?)
     ON CONFLICT(name) DO UPDATE SET
       category = excluded.category,
       definition_json = excluded.definition_json,
       updated_at = excluded.updated_at`
  ).run(
    definition.name,
    definition.category || "Custom",
    JSON.stringify(definition),
    now,
    now
  );
  return definition;
}

export function deleteCustomComponent(name: string): boolean {
  const db = getDb();
  const result = db
    .prepare("DELETE FROM custom_components WHERE name = ?")
    .run(name);
  return Number(result.changes) > 0;
}
