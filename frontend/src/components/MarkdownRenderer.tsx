import React, { Component, ReactNode, useMemo, useState } from "react";
import ReactMarkdown, { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import rehypeHighlight from "rehype-highlight";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import "katex/dist/katex.min.css";
import "highlight.js/styles/github-dark.min.css";
import { Check, Copy, Terminal } from "lucide-react";
import { sanitizeHref, stabilizeStreamingMarkdown } from "../utils/markdownNormalize";

interface MarkdownRendererProps {
  content: string;
  isStreaming?: boolean;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

class MarkdownErrorBoundary extends Component<{ fallbackText: string; children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidUpdate(prevProps: { fallbackText: string }) {
    if (prevProps.fallbackText !== this.props.fallbackText && this.state.hasError) {
      this.setState({ hasError: false });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="text-gray-100 leading-relaxed whitespace-pre-wrap break-words">
          {this.props.fallbackText}
        </div>
      );
    }
    return this.props.children;
  }
}

function extractPlainText(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(extractPlainText).join("");
  }
  if (React.isValidElement(node) && node.props) {
    return extractPlainText((node.props as { children?: ReactNode }).children);
  }
  return "";
}

const CodeBlock: React.FC<{ language: string; rawCode: string; children: ReactNode }> = ({
  language,
  rawCode,
  children,
}) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(rawCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard fallback for non-HTTPS contexts
      const el = document.createElement("textarea");
      el.value = rawCode;
      document.body.appendChild(el);
      el.select();
      document.execCommand("copy");
      document.body.removeChild(el);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <div className="my-3.5 rounded-lg border border-slate-700/80 bg-[#0d1117] overflow-hidden shadow-md">
      <div className="flex items-center justify-between px-3.5 py-2 bg-slate-900/95 border-b border-slate-700/70 text-xs text-slate-300">
        <span className="inline-flex items-center gap-1.5 font-mono uppercase tracking-wider text-cyan-300">
          <Terminal className="w-3.5 h-3.5" />
          {language || "text"}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition-colors"
          title="Copy code"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-emerald-400" />
              <span className="text-emerald-300">Copied</span>
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <div className="overflow-x-auto p-3.5 text-sm leading-relaxed">
        <pre className="!m-0 !p-0 !bg-transparent font-mono text-[13.5px] leading-6">{children}</pre>
      </div>
    </div>
  );
};

const markdownComponents: Components = {
  h1: ({ children }) => (
    <h1 className="text-xl sm:text-2xl font-bold text-white mt-4 mb-2.5 pb-1.5 border-b border-slate-700/70 tracking-tight">
      {children}
    </h1>
  ),
  h2: ({ children }) => (
    <h2 className="text-lg sm:text-xl font-semibold text-purple-200 mt-4 mb-2 tracking-tight">
      {children}
    </h2>
  ),
  h3: ({ children }) => (
    <h3 className="text-base sm:text-lg font-semibold text-cyan-200 mt-3.5 mb-1.5">
      {children}
    </h3>
  ),
  h4: ({ children }) => (
    <h4 className="text-sm sm:text-base font-semibold text-purple-300 mt-3 mb-1">
      {children}
    </h4>
  ),
  p: ({ children }) => (
    <p className="text-gray-100 leading-7 my-2.5 break-words">{children}</p>
  ),
  ul: ({ children }) => (
    <ul className="list-disc pl-6 my-2.5 space-y-1.5 text-gray-100 leading-7">{children}</ul>
  ),
  ol: ({ children }) => (
    <ol className="list-decimal pl-6 my-2.5 space-y-1.5 text-gray-100 leading-7">{children}</ol>
  ),
  li: ({ children }) => <li className="pl-1 marker:text-purple-400">{children}</li>,
  blockquote: ({ children }) => (
    <blockquote className="my-3 pl-4 border-l-4 border-purple-500/80 bg-purple-950/20 py-2 pr-3 rounded-r text-gray-200 italic">
      {children}
    </blockquote>
  ),
  hr: () => <hr className="my-4 border-slate-700/80" />,
  strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
  em: ({ children }) => <em className="italic text-gray-200">{children}</em>,
  a: ({ href, children }) => {
    const safeUrl = sanitizeHref(href);
    if (!safeUrl) {
      return <span className="text-gray-300 underline decoration-dotted">{children}</span>;
    }
    return (
      <a
        href={safeUrl}
        target="_blank"
        rel="noopener noreferrer nofollow"
        className="text-cyan-300 hover:text-cyan-200 underline underline-offset-2 transition-colors"
      >
        {children}
      </a>
    );
  },
  table: ({ children }) => (
    <div className="my-3.5 w-full overflow-x-auto rounded-lg border border-slate-700/80 bg-slate-950/60">
      <table className="min-w-full border-collapse text-left text-sm">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="bg-slate-900/90 text-purple-200 border-b border-slate-700">{children}</thead>,
  tbody: ({ children }) => <tbody className="divide-y divide-slate-800/80">{children}</tbody>,
  tr: ({ children }) => <tr className="hover:bg-slate-900/40 transition-colors">{children}</tr>,
  th: ({ children }) => <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">{children}</th>,
  td: ({ children }) => <td className="px-3.5 py-2 text-gray-200 align-top">{children}</td>,
  pre: ({ children }) => {
    // Extract language and raw code from the child <code> element produced by react-markdown
    const codeChild = React.Children.toArray(children).find((c) => React.isValidElement(c)) as
      | React.ReactElement<{ className?: string; children?: ReactNode }>
      | undefined;
    const className = codeChild?.props?.className || "";
    const langMatch = /language-([a-zA-Z0-9_+-]+)/.exec(className);
    const language = langMatch ? langMatch[1] : "text";
    const rawCode = extractPlainText(codeChild?.props?.children ?? children).replace(/\n$/, "");

    return (
      <CodeBlock language={language} rawCode={rawCode}>
        {children}
      </CodeBlock>
    );
  },
  code: ({ className, children, ...props }) => {
    const isBlock = Boolean(className && /language-|hljs/.test(className));
    if (isBlock) {
      return (
        <code className={className} {...props}>
          {children}
        </code>
      );
    }
    return (
      <code
        className="px-1.5 py-0.5 mx-0.5 rounded bg-slate-800/90 border border-slate-700/60 text-cyan-200 font-mono text-[0.875em]"
        {...props}
      >
        {children}
      </code>
    );
  },
};

const SANITIZE_SCHEMA = {
  ...defaultSchema,
  attributes: {
    ...defaultSchema.attributes,
    code: [...(defaultSchema.attributes?.code || []), ["className"]],
    span: [...(defaultSchema.attributes?.span || []), ["className"]],
    div: [...(defaultSchema.attributes?.div || []), ["className"]],
  },
};

const REMARK_PLUGINS = [remarkGfm, remarkMath];
const REHYPE_PLUGINS = [
  [rehypeSanitize, SANITIZE_SCHEMA] as any,
  [rehypeKatex, { throwOnError: false, strict: false, errorColor: "#fca5a5" }] as any,
  [rehypeHighlight, { ignoreMissing: true }] as any,
];

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = React.memo(({ content, isStreaming = false }) => {
  const prepared = useMemo(
    () => stabilizeStreamingMarkdown(content || "", isStreaming),
    [content, isStreaming]
  );

  if (!prepared.trim()) return null;

  return (
    <MarkdownErrorBoundary fallbackText={content}>
      <div className="uniguru-markdown w-full max-w-none text-[15px] sm:text-[15.5px] leading-7 text-gray-100">
        <ReactMarkdown
          remarkPlugins={REMARK_PLUGINS}
          rehypePlugins={REHYPE_PLUGINS}
          components={markdownComponents}
        >
          {prepared}
        </ReactMarkdown>
      </div>
    </MarkdownErrorBoundary>
  );
});

MarkdownRenderer.displayName = "MarkdownRenderer";
