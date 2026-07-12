/**
 * Main TUI app (Ink). M0 layout:
 *   ┌──────────────────────────────────────┐
 *   │ cram · model · status                │  header
 *   ├──────────────────────────────────────┤
 *   │                                      │
 *   │   you: …                             │  chat scroll
 *   │   qol: …                             │
 *   │                                      │
 *   ├──────────────────────────────────────┤
 *   │ > type a message…                    │  input
 *   └──────────────────────────────────────┘
 *
 * M1 will add: sessions sidebar, tool output, permission modal, command palette.
 */

import React, { useEffect, useMemo, useState } from "react";
import { Box, Text, useApp, useInput } from "ink";
import TextInput from "ink-text-input";
import Spinner from "ink-spinner";

import { BackendClient } from "./client.js";

// Minimal --config <path> argv parser. tsx forwards process.argv to us.
function parseConfigArg(argv: string[]): string | undefined {
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--config" && i + 1 < argv.length) return argv[i + 1];
    if (argv[i].startsWith("--config=")) return argv[i].slice("--config=".length);
  }
  return undefined;
}

type Role = "user" | "assistant" | "system";

type Message = {
  id: number;
  role: Role;
  content: string;
  pending?: boolean;
};

type Props = {
  configPath?: string;
};

export default function App({ configPath }: Props) {
  const { exit } = useApp();
  const [client] = useState(() => new BackendClient());
  const [status, setStatus] = useState<"starting" | "ready" | "busy" | "error">("starting");
  const [model, setModel] = useState<string>("…");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const nextId = useMemo(() => {
    let n = 0;
    return () => ++n;
  }, []);

  useEffect(() => {
    const onEvent = () => {
      /* readiness handled below via "ready" */
    };
    const onExit = (code: number | null) => {
      setStatus("error");
      setErrorMsg(`backend exited (code ${code})`);
    };
    const onError = (e: Error) => {
      setStatus("error");
      setErrorMsg(e.message);
    };
    client.on("event", onEvent);
    client.on("exit", onExit);
    client.on("error", onError);

    // monkey-patch emit so the chat() generator's event stream updates state
    const origEmit = client.emit.bind(client);
    let activeAssistantId: number | null = null;
    let activeBuffer = "";
    (client as any).emit = (event: string, ...args: any[]) => {
      if (event === "event") {
        const ev = args[0];
        if (ev?.method === "ready") {
          setStatus("ready");
        } else if (ev?.method === "chat.event") {
          if (ev.params.type === "delta") {
            if (activeAssistantId == null) {
              activeAssistantId = nextId();
              activeBuffer = "";
              setMessages((m) => [
                ...m,
                { id: activeAssistantId!, role: "assistant", content: "", pending: true },
              ]);
            }
            activeBuffer += ev.params.content;
            const captured = activeAssistantId;
            const buf = activeBuffer;
            setMessages((m) => m.map((x) => (x.id === captured ? { ...x, content: buf } : x)));
          } else if (ev.params.type === "done") {
            const captured = activeAssistantId;
            setMessages((m) =>
              m.map((x) => (x.id === captured ? { ...x, pending: false } : x)),
            );
            activeAssistantId = null;
            activeBuffer = "";
            setStatus("ready");
          } else if (ev.params.type === "error") {
            const captured = activeAssistantId;
            setMessages((m) =>
              m.map((x) =>
                x.id === captured
                  ? { ...x, content: x.content + `\n\n[error: ${ev.params.content}]`, pending: false }
                  : x,
              ),
            );
            activeAssistantId = null;
            activeBuffer = "";
            setStatus("ready");
          }
        }
      }
      return origEmit(event, ...args);
    };

    try {
      client.start("python", ["-m", "cram.server"], configPath);
    } catch (e: any) {
      setStatus("error");
      setErrorMsg(e.message);
    }

    // Pull config for the header
    client
      .getConfig()
      .then((c) => setModel(`${c.provider}/${c.model}`))
      .catch((e) => {
        setStatus("error");
        setErrorMsg(e.message);
      });

    return () => {
      client.stop();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useInput((input_, key) => {
    if (key.ctrl && input_ === "c") {
      client.stop();
      exit();
    }
  });

  const submit = async (value: string) => {
    const trimmed = value.trim();
    if (!trimmed || status === "busy") return;
    setInput("");
    const userId = nextId();
    setMessages((m) => [...m, { id: userId, role: "user", content: trimmed }]);
    setStatus("busy");
    try {
      await client.chat("default", trimmed);
    } catch (e: any) {
      setStatus("error");
      setErrorMsg(e.message);
    }
  };

  return (
    <Box flexDirection="column" height="100%">
      <Box borderStyle="single" paddingX={1} flexDirection="row" justifyContent="space-between">
        <Text>
          <Text bold color="green">cram</Text>
          <Text dimColor>  v0.1.0  </Text>
          <Text color="cyan">{model}</Text>
        </Text>
        <Text>
          {status === "ready" && <Text color="green">● ready</Text>}
          {status === "busy" && (
            <Text color="yellow">
              <Spinner type="dots" /> thinking
            </Text>
          )}
          {status === "starting" && <Text dimColor>○ starting</Text>}
          {status === "error" && <Text color="red">● error</Text>}
        </Text>
      </Box>

      {errorMsg && (
        <Box paddingX={1} borderStyle="single" borderColor="red">
          <Text color="red">{errorMsg}</Text>
        </Box>
      )}

      <Box flexDirection="column" flexGrow={1} paddingX={1} paddingY={1} overflow="hidden">
        {messages.length === 0 && (
          <Text dimColor>
            (empty session — type a message and hit enter. Ctrl+C to quit.)
          </Text>
        )}
        {messages.map((m) => (
          <Box key={m.id} flexDirection="column" marginBottom={1}>
            <Text>
              <Text bold color={m.role === "user" ? "blue" : "green"}>
                {m.role === "user" ? "you" : "qol"}
              </Text>
              <Text>: </Text>
            </Text>
            <Box paddingLeft={2}>
              <Text wrap="wrap">{m.content || (m.pending ? "…" : "")}</Text>
            </Box>
          </Box>
        ))}
      </Box>

      <Box borderStyle="single" paddingX={1}>
        <Text color="magenta">{"> "}</Text>
        <TextInput value={input} onChange={setInput} onSubmit={submit} placeholder="type a message…" />
      </Box>
    </Box>
  );
}

// Entry point — parse --config, render the App.
const configPath = parseConfigArg(process.argv.slice(2));
import { render } from "ink";
render(<App configPath={configPath} />);
