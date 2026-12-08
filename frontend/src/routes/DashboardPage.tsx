import React, { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Clock3,
  MessageSquare,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useChat } from "../context/ChatContext";
import { useGuru } from "../context/GuruContext";
import { Badge, Button, Card } from "../components/ui";

const formatActivityDate = (value: string): string => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(date);
};

const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const {
    chatSessions,
    error: chatsError,
    isLoading: isChatsLoading,
    loadAllChats,
    selectChat,
  } = useChat();
  const {
    gurus,
    selectedGuru,
    selectGuru,
    isLoading: areGurusLoading,
  } = useGuru();
  const isWorkspaceLoading = isChatsLoading || areGurusLoading;

  const recentSessions = useMemo(
    () =>
      [...chatSessions]
        .sort(
          (left, right) =>
            new Date(right.lastActivity || right.createdAt).getTime() -
            new Date(left.lastActivity || left.createdAt).getTime()
        )
        .slice(0, 5),
    [chatSessions]
  );

  const continueConversation = (chatId: string) => {
    const session = chatSessions.find((item) => item.id === chatId);
    const sessionGuru = session
      ? gurus.find((guru) => guru.id === session.guru?._id)
      : undefined;
    if (sessionGuru) selectGuru(sessionGuru);
    selectChat(chatId);
    navigate("/chatpage");
  };

  return (
    <main className="relative z-10 min-h-screen bg-transparent text-ink pt-16">
      <div className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <section className="flex flex-col gap-5 border-b border-line-subtle pb-7 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-2">
            <Badge variant="cyan" size="sm">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Your learning space</span>
            </Badge>
            <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
              Welcome{user?.name ? `, ${user.name}` : " back"}
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-ink-secondary sm:text-base">
              Pick up a conversation, choose a Guru, or explore the tools in your workspace.
            </p>
          </div>
          <Button
            size="md"
            rightIcon={<ArrowRight className="h-4 w-4" />}
            onClick={() => navigate("/chatpage")}
            className="w-full sm:w-auto"
          >
            Open workspace
          </Button>
        </section>

        <section
          aria-label="Workspace overview"
          className="grid grid-cols-1 gap-4 py-6 sm:grid-cols-2 lg:grid-cols-3"
        >
          <Card variant="elevated" className="flex items-center gap-4" padding="md">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-cyan-500 text-white shadow-saas-sm">
              <MessageSquare className="h-5 w-5" />
            </span>
            <div>
              <p className="text-sm text-ink-secondary">Saved conversations</p>
              <p className="mt-0.5 text-xl font-bold">
                {isWorkspaceLoading ? "—" : chatSessions.length}
              </p>
            </div>
          </Card>
          <Card variant="elevated" className="flex items-center gap-4" padding="md">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-blue-500 text-white shadow-saas-sm">
              <Sparkles className="h-5 w-5" />
            </span>
            <div>
              <p className="text-sm text-ink-secondary">Your AI Gurus</p>
              <p className="mt-0.5 text-xl font-bold">
                {isWorkspaceLoading ? "—" : gurus.length}
              </p>
            </div>
          </Card>
          <Card variant="elevated" className="flex items-center gap-4 sm:col-span-2 lg:col-span-1" padding="md">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-teal-500 to-sky-500 text-white shadow-saas-sm">
              <BookOpen className="h-5 w-5" />
            </span>
            <div className="min-w-0">
              <p className="text-sm text-ink-secondary">Current learning focus</p>
              <p className="mt-0.5 truncate text-base font-bold">
                {isWorkspaceLoading
                  ? "Loading workspace…"
                  : selectedGuru?.subject || "Choose a Guru in your workspace"}
              </p>
            </div>
          </Card>
        </section>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <section className="lg:col-span-2">
            <div className="mb-3 flex items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold">Recent conversations</h2>
                <p className="mt-0.5 text-sm text-ink-secondary">
                  Continue where you left off.
                </p>
              </div>
              {chatSessions.length > 0 && (
                <Button
                  variant="ghost"
                  size="sm"
                  rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
                  onClick={() => navigate("/chatpage")}
                >
                  View workspace
                </Button>
              )}
            </div>

            {chatsError ? (
              <Card
                role="alert"
                variant="elevated"
                className="flex flex-col items-start gap-4 border-status-danger/30 sm:flex-row sm:items-center sm:justify-between"
                padding="lg"
              >
                <div className="flex items-start gap-3">
                  <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-status-danger" />
                  <div>
                    <h3 className="font-semibold">Conversations could not be loaded</h3>
                    <p className="mt-1 text-sm leading-relaxed text-ink-secondary">
                      {chatsError}
                    </p>
                  </div>
                </div>
                <Button
                  variant="secondary"
                  loading={isChatsLoading}
                  onClick={() => void loadAllChats()}
                  className="shrink-0"
                >
                  Retry
                </Button>
              </Card>
            ) : isWorkspaceLoading ? (
              <Card variant="elevated" className="text-sm text-ink-secondary" padding="lg" aria-live="polite">
                Loading your conversations…
              </Card>
            ) : recentSessions.length > 0 ? (
              <div className="space-y-2.5">
                {recentSessions.map((session) => (
                  <button
                    key={session.id}
                    type="button"
                    onClick={() => continueConversation(session.id)}
                    className="group flex w-full items-center gap-3 rounded-2xl border border-line-subtle glass-surface p-4 text-left transition-all hover:-translate-y-0.5 hover:border-accent/45 hover:shadow-saas-md focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent-soft text-accent-cyan">
                      <MessageSquare className="h-4 w-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-ink group-hover:text-accent transition-colors">
                        {session.title || "Untitled conversation"}
                      </span>
                      <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-muted">
                        <span>{session.guru?.name || "UniGuru"}</span>
                        <span className="inline-flex items-center gap-1">
                          <Clock3 className="h-3 w-3" />
                          {formatActivityDate(session.lastActivity || session.createdAt)}
                        </span>
                      </span>
                    </span>
                    <ArrowRight className="h-4 w-4 shrink-0 text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:text-accent-cyan" />
                  </button>
                ))}
              </div>
            ) : (
              <Card variant="elevated" className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between" padding="lg">
                <div>
                  <h3 className="font-semibold">Your next conversation starts here</h3>
                  <p className="mt-1 max-w-lg text-sm leading-relaxed text-ink-secondary">
                    Conversations you have already saved will appear here. Open the workspace to choose a Guru and begin.
                  </p>
                </div>
                <Button
                  variant="secondary"
                  rightIcon={<ArrowRight className="h-4 w-4" />}
                  onClick={() => navigate("/chatpage")}
                  className="shrink-0"
                >
                  Go to workspace
                </Button>
              </Card>
            )}
          </section>

          <aside className="space-y-3">
            <div>
              <h2 className="text-lg font-semibold">Explore UniGuru</h2>
              <p className="mt-0.5 text-sm text-ink-secondary">
                Jump into a learning tool.
              </p>
            </div>
            <Card variant="elevated" padding="none" className="divide-y divide-line-subtle overflow-hidden">
              <button
                type="button"
                onClick={() => navigate("/tools")}
                className="group flex w-full items-center gap-3 p-4 text-left transition-colors hover:bg-surface-subtle focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent"
              >
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-cyan-500 text-white">
                  <Wrench className="h-4 w-4" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium">Learning tools</span>
                  <span className="mt-0.5 block text-xs text-ink-secondary">
                    Browse available tools
                  </span>
                </span>
                <ArrowRight className="h-4 w-4 text-ink-muted group-hover:text-accent" />
              </button>
              <button
                type="button"
                onClick={() => navigate("/sanskrit-decoder")}
                className="group flex w-full items-center gap-3 p-4 text-left transition-colors hover:bg-surface-subtle focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent"
              >
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-fuchsia-500 text-white">
                  <span aria-hidden="true" className="text-lg font-semibold">ॐ</span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium">Sanskrit Decoder</span>
                  <span className="mt-0.5 block text-xs text-ink-secondary">
                    Explore sourced concept analysis
                  </span>
                </span>
                <ArrowRight className="h-4 w-4 text-ink-muted group-hover:text-accent-cyan" />
              </button>
            </Card>
          </aside>
        </div>
      </div>
    </main>
  );
};

export default DashboardPage;
