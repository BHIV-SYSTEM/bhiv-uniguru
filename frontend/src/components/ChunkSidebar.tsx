import React from "react";
import { ChevronLeft, FileText } from "lucide-react";
import { Drawer } from "./ui";

export interface ChunkItem {
  index: number;
  file: string;
  score: number;
  content: string;
}

interface ChunkSidebarProps {
  open: boolean;
  onClose: () => void;
  chunks: ChunkItem[];
  selectedChunk: ChunkItem | null;
  setSelectedChunk: (chunk: ChunkItem | null) => void;
}

const ChunkSidebar: React.FC<ChunkSidebarProps> = ({
  open,
  onClose,
  chunks,
  selectedChunk,
  setSelectedChunk,
}) => {
  return (
    <Drawer
      isOpen={open}
      onClose={onClose}
      side="right"
      size="md"
      title={selectedChunk ? "Source Chunk Details" : "Retrieved Sources"}
      description={
        selectedChunk
          ? selectedChunk.file || "Source Document"
          : `${chunks.length} retrieved chunk${chunks.length === 1 ? "" : "s"}`
      }
      className="chunk-sidebar"
    >
      {selectedChunk ? (
        <div className="space-y-4">
          <button
            type="button"
            onClick={() => setSelectedChunk(null)}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-accent hover:underline"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
            <span>Back to all chunks</span>
          </button>

          <div className="rounded-xl border border-line-subtle bg-surface-muted/60 p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold text-ink">
                Chunk {selectedChunk.index}
              </span>
              <span className="text-xs font-mono text-ink-muted">
                Score: {selectedChunk.score ? selectedChunk.score.toFixed(4) : "N/A"}
              </span>
            </div>
            <div className="text-xs text-accent font-medium">
              {selectedChunk.file || "Unknown File"}
            </div>
            <div className="pt-2 border-t border-line-subtle text-sm text-ink-secondary whitespace-pre-wrap leading-relaxed">
              {selectedChunk.content}
            </div>
          </div>
        </div>
      ) : chunks.length === 0 ? (
        <div className="text-center py-10 text-sm text-ink-muted">
          No retrieved chunks for this message.
        </div>
      ) : (
        <ul className="space-y-2.5">
          {chunks.map((chunk, idx) => (
            <li key={idx}>
              <button
                type="button"
                onClick={() => setSelectedChunk(chunk)}
                className="w-full text-left p-3.5 rounded-xl bg-surface border border-line-subtle hover:border-accent/50 hover:bg-surface-muted/60 transition-colors"
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-xs text-accent truncate">
                    <FileText className="w-3.5 h-3.5 shrink-0" />
                    Chunk {chunk.index} · {chunk.file || "Unknown File"}
                  </span>
                  <span className="text-[11px] font-mono text-ink-muted shrink-0">
                    {chunk.score ? chunk.score.toFixed(3) : "N/A"}
                  </span>
                </div>
                <p className="text-xs text-ink-secondary line-clamp-3 leading-relaxed">
                  {chunk.content}
                </p>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Drawer>
  );
};

export default ChunkSidebar;
