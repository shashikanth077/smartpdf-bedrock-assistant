import ReactMarkdown from "react-markdown";
import CitationList from "../CitationList/CitationList";

function time(iso) {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

/** One Q&A turn: user question + assistant answer (markdown, no raw HTML) + sources. */
export default function MessageBubble({ message }) {
  return (
    <article className="turn" aria-label="Question and answer">
      <div className={`bubble bubble--user ${message.action ? "bubble--action" : ""}`}>
        {message.action && <span className="badge text-bg-light me-2">Study tool</span>}
        <span>{message.question}</span>
      </div>
      <div className="bubble bubble--assistant">
        <div className="bubble__meta small text-body-secondary">
          SmartPDF {message.created_at && <time dateTime={message.created_at}>· {time(message.created_at)}</time>}
        </div>
        <div className="markdown-body">
          <ReactMarkdown>{message.answer}</ReactMarkdown>
        </div>
        <CitationList citations={message.citations} />
      </div>
    </article>
  );
}
