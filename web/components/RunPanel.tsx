"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { RunState } from "@/lib/types";
import { Button, Card, Notice } from "./ui";

const POLL_MS = 2000;

export function RunPanel({ onDone }: { onDone: () => void }) {
  const [data, setData] = useState("data");
  const [useLlm, setUseLlm] = useState(false);
  const [state, setState] = useState<RunState>({ state: "idle", message: "" });
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const stop = () => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
  };
  useEffect(() => stop, []);

  const poll = () => {
    stop();
    timer.current = setInterval(async () => {
      const s = await api.get<RunState>("/api/run").catch(() => null);
      if (!s) return;
      setState(s);
      if (s.state !== "running") {
        stop();
        if (s.state === "done") onDone();
      }
    }, POLL_MS);
  };

  const start = async () => {
    setError(null);
    try {
      setState(await api.send<RunState>("POST", "/api/run", { data, use_llm: useLlm }));
      poll();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const running = state.state === "running";
  return (
    <Card title="Run the pipeline">
      <div className="space-y-3 p-4">
        <label className="block">
          <span className="mb-1 block text-[12px] font-medium text-muted">Document folder (relative to the project root)</span>
          <input
            value={data}
            onChange={(e) => setData(e.target.value)}
            disabled={running}
            className="w-full rounded border border-line bg-paper px-3 py-1.5 font-mono text-[13px]"
          />
        </label>
        <label className="flex items-start gap-2 text-[13px]">
          <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} disabled={running} className="mt-1" />
          <span>
            Use AI stages
            <span className="block text-[12px] text-muted">Needs API keys in .env. Off runs the deterministic checks only.</span>
          </span>
        </label>
        <Button tone="primary" onClick={start} disabled={running} className="w-full">
          {running ? "Running…" : "Run pipeline"}
        </Button>
        {running && <Notice>{state.message}. Large packages can take several minutes.</Notice>}
        {state.state === "done" && <Notice>Finished: {state.message}.</Notice>}
        {(error || state.state === "error") && <Notice tone="error">{error ?? state.message}</Notice>}
      </div>
    </Card>
  );
}
