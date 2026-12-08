"use client";
import { useState } from "react";

type StreamEvent = {
  stage: string;
  detail: string;
  data?: Record<string, unknown> | null;
};

export default function HomePage() {
  const [url, setUrl] = useState("https://example.com");
  const [logs, setLogs] = useState<string[]>([]);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [running, setRunning] = useState(false);

  const handleExtract = () => {
    setLogs([]);
    setResult(null);
    setRunning(true);

    const source = new EventSource(
      `http://127.0.0.1:8000/extract/stream?url=${encodeURIComponent(url)}`
    );
    //EventSource is a browser API that connects to an SSE endpoint
    //encodeURIComponent(url)? It safely encodes the URL so it can be included inside another URL's query parameter.

    source.onmessage = (event) => {
      const parsed: StreamEvent = JSON.parse(event.data);
      setLogs((prev) => [...prev, `[${parsed.stage}] ${parsed.detail}`]);

      if (parsed.stage === "done" && parsed.data) {
        setResult(parsed.data);
        source.close();
        setRunning(false);
      } else if (parsed.stage === "error") {
        source.close();
        setRunning(false);
      }
    };

    source.onerror = () => {
      source.close();
      setRunning(false);
    };
  };

  return (
    <main className="mx-auto max-w-3xl p-8 space-y-6">
      <h1 className="text-2xl font-bold text-red-300">Web Intelligence Extractor</h1>

      <div className="flex gap-2">
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://company.com"
          className="flex-1 rounded border px-3 py-2 text-white"
        />
        <button
          onClick={handleExtract}
          disabled={running}
          className="rounded bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
        >
          {running ? "Running..." : "Extract"}
        </button>
      </div>

      <div className="rounded bg-zinc-900 p-4 text-sm text-green-400 space-y-1">
        {logs.map((line, i) => (
          <div key={i}>{line}</div>
        ))}
      </div>

      {result && (
        <pre className="overflow-auto rounded bg-zinc-100 p-4 text-xs text-black">
          {JSON.stringify(result, null, 2)}
        </pre>
      )}
    </main>
  );
}
