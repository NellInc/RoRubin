// File adapter for a JavaScript Decisions client. No built-in network transport.
// Supply decide({ provider, context, questions }) => [{ id, score }, ...].
import { createHash } from "node:crypto";
import { readFile, writeFile, access } from "node:fs/promises";
import { basename } from "node:path";

export async function scoreFile(path, approvedDigest, expectedProvider, decide) {
  const bytes = await readFile(path);
  const sha256 = createHash("sha256").update(bytes).digest("hex");
  if (sha256 !== approvedDigest || basename(path) !== sha256 + ".request")
    throw Error("Review the exact request before submitting it");
  const batch = JSON.parse(bytes);
  if (!expectedProvider || batch.provider !== expectedProvider ||
      typeof batch.context !== "string" || !batch.questions)
    throw Error("Wrong provider or malformed batch");
  const target = path.slice(0, -8) + ".answer";
  try {
    await access(target);
    throw Error("Already answered");
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
  const pending = new Set(Object.keys(batch.questions));
  const scores = Object.create(null);
  for (const { id, score } of await decide(batch)) {
    if (!pending.delete(id)) throw Error("Unknown or duplicate answer ID");
    if (typeof score !== "boolean" &&
        !(Number.isFinite(score) && score >= 0 && score <= 1))
      throw Error("Invalid yes score");
    scores[id] = score;
  }
  if (pending.size) throw Error("Missing answers");
  await writeFile(target, JSON.stringify({ sha256, scores }), { flag: "wx" });
}
