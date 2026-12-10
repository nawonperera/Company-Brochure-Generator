"use client";

import { useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

type VerifiedField = {
    value: string;
    verified: boolean;
    citation: string | null;
};

type VerifiedCompanyProfile = {
    company_name: VerifiedField;
    tagline?: VerifiedField | null;
    summary: string;
    core_products: {
        name: VerifiedField;
        description: string;
        price: VerifiedField | null;
    }[];
    key_capabilities?: VerifiedField[];
    target_audience?: VerifiedField[];
    use_cases?: VerifiedField[];
    pricing_summary?: string | null;
    leadership_team: {
        name: VerifiedField;
        role: string;
    }[];
    company_culture_and_careers?: string | null;
};

type StreamEvent = {
    stage: string;
    detail: string;
    data?: VerifiedCompanyProfile | null;
};

type BrochureTone = "professional" | "humorous" | "concise";

type BrochureResult = {
    company_name: string;
    tone: BrochureTone;
    markdown: string;
};

function renderInlineBold(text: string) {
    return text.split(/(\*\*[^*]+\*\*)/g).map((part, idx) => {
        if (part.startsWith("**") && part.endsWith("**")) {
            return <strong key={idx}>{part.slice(2, -2)}</strong>;
        }
        return <span key={idx}>{part}</span>;
    });
}

function MarkdownPreview({ markdown }: { markdown: string }) {
    const lines = markdown.split(/\r?\n/);
    const blocks: React.ReactNode[] = [];
    let listItems: string[] = [];

    const flushList = (keyPrefix: number) => {
        if (listItems.length === 0) return;
        blocks.push(
            <ul
                key={`ul-${keyPrefix}`}
                className="list-disc pl-6 space-y-1 text-zinc-200"
            >
                {listItems.map((item, idx) => (
                    <li key={idx}>{renderInlineBold(item)}</li>
                ))}
            </ul>,
        );
        listItems = [];
    };

    lines.forEach((line, idx) => {
        const trimmed = line.trim();
        if (/^[-*]\s+/.test(trimmed)) {
            listItems.push(trimmed.replace(/^[-*]\s+/, ""));
            return;
        }

        flushList(idx);
        if (!trimmed) return;

        if (trimmed.startsWith("### ")) {
            blocks.push(
                <h3
                    key={idx}
                    className="text-base font-semibold text-zinc-100 pt-2"
                >
                    {renderInlineBold(trimmed.slice(4))}
                </h3>,
            );
        } else if (trimmed.startsWith("## ")) {
            blocks.push(
                <h2
                    key={idx}
                    className="text-lg font-semibold text-white border-b border-zinc-700 pb-1 pt-3"
                >
                    {renderInlineBold(trimmed.slice(3))}
                </h2>,
            );
        } else if (trimmed.startsWith("# ")) {
            blocks.push(
                <h1 key={idx} className="text-2xl font-bold text-white">
                    {renderInlineBold(trimmed.slice(2))}
                </h1>,
            );
        } else {
            blocks.push(
                <p key={idx} className="text-sm leading-relaxed text-zinc-200">
                    {renderInlineBold(trimmed)}
                </p>,
            );
        }
    });

    flushList(lines.length);
    return <div className="space-y-2">{blocks}</div>;
}

export default function HomePage() {
    const [url, setUrl] = useState("");
    const [logs, setLogs] = useState<string[]>([]);
    const [result, setResult] = useState<VerifiedCompanyProfile | null>(null);
    const [running, setRunning] = useState(false);

    const [tone, setTone] = useState<BrochureTone>("professional");
    const [brochure, setBrochure] = useState<BrochureResult | null>(null);
    const [generatingBrochure, setGeneratingBrochure] = useState(false);
    const [brochureError, setBrochureError] = useState<string | null>(null);
    const [viewMode, setViewMode] = useState<"preview" | "raw">("preview");
    const [copied, setCopied] = useState(false);

    const generateBrochureFromProfile = async (
        profile: VerifiedCompanyProfile,
        selectedTone: BrochureTone,
    ) => {
        setGeneratingBrochure(true);
        setBrochureError(null);
        setCopied(false);
        setLogs((prev) => [
            ...prev,
            `[brochure] Generating ${selectedTone} Markdown brochure...`,
        ]);

        try {
            const response = await fetch(`${API_BASE}/brochure/from-profile`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ profile, tone: selectedTone }),
            });

            if (!response.ok) {
                const err = await response.json().catch(() => ({}));
                throw new Error(
                    err.detail || `Request failed (${response.status})`,
                );
            }

            const data: BrochureResult = await response.json();
            setBrochure(data);
            setLogs((prev) => [
                ...prev,
                `[brochure_done] Brochure ready (${data.markdown.length.toLocaleString()} chars).`,
            ]);
        } catch (err) {
            const message =
                err instanceof Error
                    ? err.message
                    : "Failed to generate brochure.";
            setBrochureError(message);
            setLogs((prev) => [...prev, `[error] ${message}`]);
        } finally {
            setGeneratingBrochure(false);
        }
    };

    const handleExtract = () => {
        const trimmedUrl = url.trim();
        setUrl(trimmedUrl);
        setLogs([]);
        setResult(null);
        setBrochure(null);
        setBrochureError(null);
        setRunning(true);

        let finished = false;
        const source = new EventSource(
            `${API_BASE}/extract/stream?url=${encodeURIComponent(trimmedUrl)}`,
        );
        //EventSource is a browser API that connects to an SSE endpoint
        //encodeURIComponent(url)? It safely encodes the URL so it can be included inside another URL's query parameter.

        source.onmessage = (event) => {
            const parsed: StreamEvent = JSON.parse(event.data);
            setLogs((prev) => [...prev, `[${parsed.stage}] ${parsed.detail}`]);

            if (parsed.stage === "done" && parsed.data) {
                finished = true;
                setResult(parsed.data);
                source.close();
                setRunning(false);
                void generateBrochureFromProfile(parsed.data, tone);
            } else if (parsed.stage === "error") {
                finished = true;
                source.close();
                setRunning(false);
            }
        };

        source.onerror = () => {
            if (!finished) {
                setLogs((prev) => [
                    ...prev,
                    "[error] Stream disconnected or backend unreachable.",
                ]);
            }
            source.close();
            setRunning(false);
        };
    };

    const handleGenerateBrochure = () => {
        if (!result) return;
        void generateBrochureFromProfile(result, tone);
    };

    const handleCopyMarkdown = async () => {
        if (!brochure) return;
        await navigator.clipboard.writeText(brochure.markdown);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    const handleDownloadMarkdown = () => {
        if (!brochure) return;
        const slug =
            brochure.company_name
                .trim()
                .toLowerCase()
                .replace(/[^a-z0-9_-]+/g, "-")
                .replace(/^-|-$/g, "") || "company";
        const blob = new Blob([brochure.markdown], {
            type: "text/markdown;charset=utf-8",
        });
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = `${slug}-brochure.md`;
        link.click();
        URL.revokeObjectURL(objectUrl);
    };

    return (
        <main className="mx-auto w-full max-w-5xl p-8 space-y-6">
            <h1 className="text-2xl font-bold text-red-300">
                Web Intelligence Extractor
            </h1>

            <div className="flex flex-wrap gap-2">
                <input
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    placeholder="https://company.com"
                    className="min-w-60 flex-1 rounded border border-zinc-700 bg-zinc-950 px-3 py-2 text-white"
                />
                <select
                    value={tone}
                    onChange={(e) => setTone(e.target.value as BrochureTone)}
                    aria-label="Brochure tone"
                    className="rounded border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-white"
                >
                    <option value="professional">Professional</option>
                    <option value="humorous">Humorous</option>
                    <option value="concise">Concise</option>
                </select>
                <button
                    onClick={handleExtract}
                    disabled={running || generatingBrochure}
                    className="rounded bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
                >
                    {running
                        ? "Extracting..."
                        : generatingBrochure
                          ? "Writing Brochure..."
                          : "Extract & Build Brochure"}
                </button>
            </div>

            <div className="rounded bg-zinc-900 p-4 text-sm text-green-400 space-y-1 min-h-12">
                {logs.length === 0 ? (
                    <div className="text-zinc-500">
                        Enter a URL, choose a tone, and click Extract &amp;
                        Build Brochure to stream progress...
                    </div>
                ) : (
                    logs.map((line, i) => <div key={i}>{line}</div>)
                )}
            </div>

            {result && (
                <section className="rounded border border-zinc-800 bg-zinc-900/70 p-4 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                            <h2 className="text-lg font-semibold text-white">
                                Company Brochure Generator
                            </h2>
                            <p className="text-xs text-zinc-400">
                                Uses only verified facts from{" "}
                                {result.company_name.value}
                            </p>
                        </div>

                        <button
                            onClick={handleGenerateBrochure}
                            disabled={generatingBrochure || running}
                            className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                        >
                            {generatingBrochure
                                ? "Generating..."
                                : "Regenerate Brochure"}
                        </button>
                    </div>

                    {brochureError && (
                        <div className="rounded bg-red-950/60 border border-red-800 p-3 text-sm text-red-300">
                            {brochureError}
                        </div>
                    )}

                    {brochure && (
                        <div className="space-y-3 border-t border-zinc-800 pt-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex gap-1 rounded bg-zinc-950 p-1 text-xs">
                                    <button
                                        onClick={() => setViewMode("preview")}
                                        className={`rounded px-2.5 py-1 ${
                                            viewMode === "preview"
                                                ? "bg-zinc-800 text-white"
                                                : "text-zinc-400"
                                        }`}
                                    >
                                        Preview
                                    </button>
                                    <button
                                        onClick={() => setViewMode("raw")}
                                        className={`rounded px-2.5 py-1 ${
                                            viewMode === "raw"
                                                ? "bg-zinc-800 text-white"
                                                : "text-zinc-400"
                                        }`}
                                    >
                                        Raw Markdown
                                    </button>
                                </div>

                                <div className="flex gap-2 text-xs">
                                    <button
                                        onClick={handleCopyMarkdown}
                                        className="rounded border border-zinc-700 px-3 py-1.5 text-zinc-200 hover:bg-zinc-800"
                                    >
                                        {copied ? "Copied!" : "Copy Markdown"}
                                    </button>
                                    <button
                                        onClick={handleDownloadMarkdown}
                                        className="rounded bg-zinc-100 px-3 py-1.5 font-medium text-zinc-900 hover:bg-white"
                                    >
                                        Download .md
                                    </button>
                                </div>
                            </div>

                            {viewMode === "preview" ? (
                                <div className="rounded border border-zinc-800 bg-zinc-950 p-5">
                                    <MarkdownPreview
                                        markdown={brochure.markdown}
                                    />
                                </div>
                            ) : (
                                <pre className="overflow-auto rounded border border-zinc-800 bg-zinc-950 p-4 text-xs text-zinc-200">
                                    {brochure.markdown}
                                </pre>
                            )}
                        </div>
                    )}
                </section>
            )}

            {result && (
                <details className="rounded border border-zinc-800 bg-zinc-950 p-4">
                    <summary className="cursor-pointer text-sm font-medium text-zinc-300">
                        Verified Profile JSON
                    </summary>
                    <pre className="mt-3 overflow-auto rounded bg-zinc-100 p-4 text-xs text-black">
                        {JSON.stringify(result, null, 2)}
                    </pre>
                </details>
            )}
        </main>
    );
}
