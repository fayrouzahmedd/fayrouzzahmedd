import { useState } from "react";
import axios from "axios";
import "./index.css";

const UPLOAD_API = "/api/v1/papers/upload";
const CHAT_API = "/api/v1/chat";

export default function App() {
  const [file, setFile] = useState(null);
  const [paper, setPaper] = useState(null);
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);

    setUploading(true);
    setError("");
    setMessages([]);

    try {
      console.log("Uploading to:", UPLOAD_API);

      const response = await axios.post(UPLOAD_API, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setPaper(response.data);
    } catch (err) {
      console.error("Upload error:", err);
      console.error("Response data:", err.response?.data);
      setError(err.response?.data?.detail || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    if (!query.trim() || !paper?.paper_id) return;

    const userMessage = { role: "user", text: query };
    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);
    setError("");

    try {
      const response = await axios.post(CHAT_API, {
        paper_id: paper.paper_id,
        query,
      });

      const assistantMessage = {
        role: "assistant",
        text: response.data.answer,
        sources: response.data.sources || [],
        action: response.data.action,
        presentation_url: response.data.presentation_url,
        presentation_filename: response.data.presentation_filename,
      };

      setMessages((prev) => [...prev, assistantMessage]);
      setQuery("");
    } catch (err) {
      setError(err.response?.data?.detail || "Request failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <h1>Research Assistant</h1>
      <p className="subtitle">
        Upload a paper, chat with it, or ask for a PowerPoint presentation.
      </p>

      <div className="card">
        <h2>1. Upload PDF</h2>
        <form className="form" onSubmit={handleUpload}>
          <input
            type="file"
            accept=".pdf"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <button type="submit" disabled={uploading || !file}>
            {uploading ? "Uploading..." : "Upload PDF"}
          </button>
        </form>

        {paper && (
          <div className="upload-success">
            <p><strong>Paper:</strong> {paper.paper_title}</p>
            <p><strong>Paper ID:</strong> {paper.paper_id}</p>
            <p><strong>Chunks indexed:</strong> {paper.chunks_count}</p>
          </div>
        )}
      </div>

      <div className="card">
        <h2>2. Chat with uploaded paper</h2>
        <form className="form" onSubmit={handleSend}>
          <textarea
            rows={4}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder='Examples:
- Summarize the methodology of this paper
- What dataset was used?
- Generate a PowerPoint presentation for this paper'
            disabled={!paper}
          />
          <button type="submit" disabled={loading || !paper || !query.trim()}>
            {loading ? "Processing..." : "Send"}
          </button>
        </form>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="messages">
        {messages.map((msg, index) => (
          <div key={index} className={`message ${msg.role}`}>
            <p className="message-role">{msg.role === "user" ? "You" : "Assistant"}</p>
            <p>{msg.text}</p>

            {msg.action === "presentation" && msg.presentation_url && (
              <a
                className="download-link"
                href={msg.presentation_url}
                target="_blank"
                rel="noreferrer"
              >
                Download PowerPoint
              </a>
            )}

            {msg.sources?.length > 0 && (
              <div className="sources">
                <h4>Grounding Sources</h4>
                {msg.sources.map((source, i) => (
                  <div key={i} className="source">
                    <p className="source-meta">
                      Chunk {source.metadata.chunk_index}
                    </p>
                    <p>{source.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}