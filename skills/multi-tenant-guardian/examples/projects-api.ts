// projects-api.ts: the API routes and job that use the tables in projects-tenancy.sql.
// Server-side code. `db` connects with the service key (it bypasses row-level security);
// `userDb(req)` connects as the signed-in user (row-level security applies).

import { db, userDb, cache, queue, verifyWebhook } from "./platform";

// GET /api/projects/:id
export async function getProject(req: Request, id: string) {
  const cached = await cache.get(`project:${id}`);
  if (cached) return Response.json(cached);
  const project = await userDb(req).from("projects").select("*").eq("id", id).single();
  await cache.set(`project:${id}`, project, { ttl: 300 });
  return Response.json(project);
}

// POST /api/projects  body: { tenantId, name }
export async function createProject(req: Request) {
  const { tenantId, name } = await req.json();
  const user = await requireUser(req);
  const row = await db.from("projects").insert({ tenant_id: tenantId, name, created_by: user.id }).select().single();
  await queue.send("project-created", { projectId: row.id });
  return Response.json(row, { status: 201 });
}

// Job: send the "project created" email to everyone in the workspace.
export async function onProjectCreated(job: { projectId: number }) {
  const project = await db.from("projects").select("*").eq("id", job.projectId).single();
  const members = await db.from("memberships").select("email").eq("tenant_id", project.tenant_id);
  await sendEmail(members.map((m) => m.email), `New project: ${project.name}`);
}

// POST /api/webhooks/billing: the billing provider reports a paid invoice.
export async function billingWebhook(req: Request) {
  const event = await verifyWebhook(req);
  await db.from("invoices").update({ paid: true }).eq("id", event.data.metadata.invoice_id);
  return new Response(null, { status: 204 });
}

declare function requireUser(req: Request): Promise<{ id: string }>;
declare function sendEmail(to: string[], subject: string): Promise<void>;
