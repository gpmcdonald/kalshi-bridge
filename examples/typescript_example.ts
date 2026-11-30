// Optional Node 24+ client. The bridge itself stays Python/FastAPI.
import { env } from "node:process";

type Tool = "get_exchange_status" | "get_exchange_schedule";
type RpcRequest = {
  jsonrpc: "2.0";
  id?: number;
  method: string;
  params?: object;
};
type RpcReply = {
  result?: { protocolVersion?: string; isError?: boolean; content?: { type: string; text: string }[] };
  error?: { message: string };
};

async function main() {
  const endpoint = new URL(env.BRIDGE_EXAMPLE_URL ?? "http://127.0.0.1:8787/mcp");
  const token = env.BRIDGE_TOKEN ?? "";
  const loopback = ["127.0.0.1", "[::1]"].includes(endpoint.hostname);
  if ((endpoint.protocol !== "https:" && !(endpoint.protocol === "http:" && loopback)) ||
      endpoint.pathname !== "/mcp" || endpoint.username || endpoint.password || endpoint.search || endpoint.hash) {
    throw new Error("Use a trusted HTTPS /mcp URL or loopback HTTP");
  }
  if (!/^[0-9a-fA-F]{64}$/.test(token)) throw new Error("Set BRIDGE_TOKEN in the environment");
  let version: string | undefined;

  async function rpc(request: RpcRequest): Promise<RpcReply | undefined> {
    const headers = {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      ...(version ? { "MCP-Protocol-Version": version } : {}),
    };
    const response = await fetch(endpoint, {
      method: "POST", headers, body: JSON.stringify(request),
      signal: AbortSignal.timeout(15000), redirect: "error",
    });
    if (!response.ok) throw new Error(`Bridge returned HTTP ${response.status}`);
    if (response.status === 202) return;
    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null) throw new Error("Invalid JSON-RPC response");
    const reply = body as RpcReply;
    if (reply.error) throw new Error(reply.error.message);
    return reply;
  }

  version = (await rpc({ jsonrpc: "2.0", id: 1, method: "initialize", params: {
    protocolVersion: "2025-11-25", capabilities: {}, clientInfo: { name: "kalshi-ts-example", version: "1.0" },
  }}))?.result?.protocolVersion;
  if (typeof version !== "string") throw new Error("No negotiated MCP version");
  await rpc({ jsonrpc: "2.0", method: "notifications/initialized" });

  async function read(name: Tool, id: number): Promise<unknown> {
    const result = (await rpc({ jsonrpc: "2.0", id, method: "tools/call",
      params: { name, arguments: {} },
    }))?.result;
    const text = result?.content?.[0]?.text;
    if (typeof text !== "string") throw new Error("Unexpected tool result");
    if (result?.isError) throw new Error(text);
    return JSON.parse(text) as unknown;
  }

  const [status, schedule] = await Promise.all([read("get_exchange_status", 2), read("get_exchange_schedule", 3)]);
  console.log(JSON.stringify({ status, schedule }, null, 2));
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
