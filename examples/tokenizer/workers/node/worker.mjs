import readline from "node:readline";

const CONTRACT_VERSION = 1;

function tokenize(text) {
  return text
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean);
}

function handle(request) {
  const id = request.id;

  if (request.op === "describe") {
    return {
      id,
      ok: true,
      result: {
        name: "node",
        contractVersion: CONTRACT_VERSION,
        capabilities: ["tokenize"],
      },
    };
  }

  if (request.op === "run") {
    const testCase = request.case ?? {};
    if (testCase.op !== "tokenize" || typeof testCase.input !== "string") {
      return {
        id,
        ok: false,
        error: {
          code: "INVALID_ARGUMENT",
          message: "expected op=tokenize with a string input",
        },
      };
    }
    return { id, ok: true, output: tokenize(testCase.input) };
  }

  return {
    id,
    ok: false,
    error: { code: "INVALID_ARGUMENT", message: `unknown op: ${request.op}` },
  };
}

process.stdin.setEncoding("utf8");
const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });

for await (const line of rl) {
  if (!line.trim()) continue;
  let response;
  try {
    response = handle(JSON.parse(line));
  } catch (error) {
    response = {
      id: null,
      ok: false,
      error: { code: "INVALID_ARGUMENT", message: `invalid JSON: ${error.message}` },
    };
  }
  process.stdout.write(JSON.stringify(response) + "\n");
}
