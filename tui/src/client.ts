/**
 * JSON-RPC client over stdio. Spawns the Python backend and pipes
 * newline-delimited JSON in both directions.
 *
 * Events (notifications from backend) arrive as {method, params} without `id`.
 * Responses to our requests carry `id` (and either `result` or `error`).
 *
 * We expose a tiny typed surface — enough for M0. M1+ will add the
 * tool/permission protocol on top.
 */

import { spawn, ChildProcessWithoutNullStreams } from "node:child_process";
import { EventEmitter } from "node:events";

export type BackendEvent = {
  method: string;
  params: { type: string; content: string };
};

export type BackendConfig = {
  model: string;
  base_url: string;
  provider: string;
};

export class BackendClient extends EventEmitter {
  private child: ChildProcessWithoutNullStreams | null = null;
  private nextId = 1;
  private pending = new Map<number, { resolve: (v: any) => void; reject: (e: any) => void }>();
  private buffer = "";

  start(pythonCmd = "python", serverArgs: string[] = ["-m", "cram.server"], configPath?: string): void {
    const args = [...serverArgs];
    if (configPath) args.push("--config", configPath);

    this.child = spawn(pythonCmd, args, {
      stdio: ["pipe", "pipe", "pipe"],
      env: process.env,
    });

    this.child.stdout.setEncoding("utf8");
    this.child.stdout.on("data", (chunk: string) => this._onStdout(chunk));
    this.child.stderr.setEncoding("utf8");
    this.child.stderr.on("data", (chunk: string) => {
      process.stderr.write(`[backend] ${chunk}`);
    });
    this.child.on("exit", (code) => this.emit("exit", code));
    this.child.on("error", (err) => this.emit("error", err));
  }

  stop(): void {
    this.child?.kill();
    this.child = null;
  }

  private _onStdout(chunk: string) {
    this.buffer += chunk;
    let nl: number;
    while ((nl = this.buffer.indexOf("\n")) !== -1) {
      const line = this.buffer.slice(0, nl).trim();
      this.buffer = this.buffer.slice(nl + 1);
      if (!line) continue;
      let msg: any;
      try {
        msg = JSON.parse(line);
      } catch (e) {
        process.stderr.write(`[backend] non-JSON line: ${line}\n`);
        continue;
      }
      if (typeof msg.id === "number" && (msg.result !== undefined || msg.error !== undefined)) {
        const p = this.pending.get(msg.id);
        if (p) {
          this.pending.delete(msg.id);
          if (msg.error) p.reject(new Error(msg.error.message || "backend error"));
          else p.resolve(msg.result);
        }
      } else if (msg.method) {
        this.emit("event", msg as BackendEvent);
      }
    }
  }

  private _send(method: string, params: any = {}): Promise<any> {
    if (!this.child) return Promise.reject(new Error("backend not started"));
    const id = this.nextId++;
    const payload = JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n";
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.child!.stdin.write(payload);
    });
  }

  ping(): Promise<{ pong: boolean }> {
    return this._send("ping");
  }

  getConfig(): Promise<BackendConfig> {
    return this._send("config.get");
  }

  /**
   * Streams a chat. Yields each "delta" event content; resolves when
   * the backend sends the final "done" event + RPC response.
   */
  async chat(sessionId: string, message: string): Promise<void> {
    if (!this.child) throw new Error("backend not started");
    const id = this.nextId++;
    const payload = JSON.stringify({
      jsonrpc: "2.0",
      id,
      method: "chat",
      params: { session_id: sessionId, message },
    }) + "\n";

    let resolveDone!: () => void;
    let rejectDone!: (e: Error) => void;
    const done = new Promise<void>((res, rej) => {
      resolveDone = res;
      rejectDone = rej;
    });

    const onEvent = (ev: BackendEvent) => {
      if (ev.method === "chat.event") {
        const t = ev.params.type;
        if (t === "delta") {
          this.emit("delta", ev.params.content);
        } else if (t === "error") {
          rejectDone(new Error(ev.params.content));
        } else if (t === "done") {
          // wait for the RPC response too
        }
      }
    };
    const onResponse = (resp: { id: number; result?: any; error?: any }) => {
      if (resp.id === id) {
        if (resp.error) rejectDone(new Error(resp.error.message));
        else resolveDone();
      }
    };
    this.on("event", onEvent);
    this.on("response", onResponse);

    // Wrap _send-ish behavior inline because we need both event stream and response correlation.
    this.pending.set(id, {
      resolve: (result) => {
        this.emit("response", { id, result });
      },
      reject: (err) => {
        this.emit("response", { id, error: err });
      },
    });
    this.child.stdin.write(payload);

    try {
      await done;
    } finally {
      this.off("event", onEvent);
      this.off("response", onResponse);
      this.pending.delete(id);
    }
  }
}
