import { ArrowLeft, ArrowRight, BarChart3, Bot, FilePenLine, Plug, Settings2 } from "lucide-react";
import { Link } from "react-router-dom";
import "../components/LearningTools.css";

const plannedTools = [
  { title: "Select Model", description: "Choose an AI model for your chat.", icon: Bot, status: "Planned" },
  { title: "Scrape Data", description: "Gather and analyze information from other sources.", icon: Settings2, status: "Planned" },
  { title: "Analytics Dashboard", description: "Track your learning progress.", icon: BarChart3, status: "Coming soon" },
  { title: "Custom Integrations", description: "Connect external services.", icon: Plug, status: "Coming soon" },
  { title: "Note Taking", description: "Save and organize your insights.", icon: FilePenLine, status: "Coming soon" },
];

export default function ToolsPage() {
  return (
    <main className="learning-tools tools-dashboard" lang="en">
      <div className="learning-tools__frame">
        <Link to="/chatpage" className="ui-button ui-button--ghost learning-tools__back">
          <ArrowLeft size={17} aria-hidden="true" />
          Back to Chat
        </Link>
        <header className="tools-dashboard__intro">
          <h1>Tools</h1>
          <p>Explore Sanskrit concepts and see what’s planned for the UniGuru workspace.</p>
        </header>

        <section className="ui-card tools-dashboard__featured" aria-labelledby="decoder-tool-title">
          <div className="tools-dashboard__feature-content">
            <span className="learning-tools__status">Available tool</span>
            <h2 id="decoder-tool-title">Sanskrit Knowledge Decoder</h2>
            <p>
              Explore a concept’s sound, roots, grammar, and meaning. Review the knowledge graph,
              evidence classifications, and replay details when the runtime supplies them.
            </p>
            <Link to="/sanskrit-decoder" className="ui-button ui-button--primary">
              Open Sanskrit Decoder <ArrowRight size={17} aria-hidden="true" />
            </Link>
            <p className="tools-dashboard__runtime">Runtime status is checked when you open the Decoder.</p>
          </div>
          <div className="tools-dashboard__emblem" aria-hidden="true" lang="sa">ॐ</div>
        </section>

        <section className="tools-dashboard__planned" aria-labelledby="planned-tools-title">
          <header>
            <h2 id="planned-tools-title">Planned features</h2>
            <p>These tools are currently unavailable.</p>
          </header>
          <ul className="tools-dashboard__grid">
            {plannedTools.map(({ title, description, icon: Icon, status }) => (
              <li className="ui-card tools-dashboard__planned-card" key={title}>
                <div className="tools-dashboard__card-top">
                  <Icon size={20} aria-hidden="true" />
                  <span>{status}</span>
                </div>
                <h3>{title}</h3>
                <p>{description}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </main>
  );
}
