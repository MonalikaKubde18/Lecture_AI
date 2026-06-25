import { useState, useRef } from "react";
import axios from "axios";

function App() {

  const sourceRef = useRef(null);
  const [file, setFile] = useState(null);
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [transcript, setTranscript] = useState("");
  const [liveNotes, setLiveNotes] = useState("");
  const [previewHeading, setPreviewHeading] = useState("No section yet");
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState("");
  const [processing, setProcessing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [lastUpdate, setLastUpdate] = useState("");
  const [currentJobId, setCurrentJobId] = useState(null);
  const [downloadUrl, setDownloadUrl] = useState("http://127.0.0.1:5000/download-pdf");

  const closeSource = () => {
    if (sourceRef.current) {
      sourceRef.current.close();
      sourceRef.current = null;
    }
  };

  const waitForJob = (jobId) => {
    closeSource();
    setNotes("");
    setLiveNotes("");
    setPreviewHeading("No section yet");
    setTranscript("");
    setCurrentJobId(jobId);
    setProcessing(true);
    setProgress(0);
    setLastUpdate("");

    return new Promise((resolve, reject) => {
      const source = new EventSource(`http://127.0.0.1:5000/stream-status/${jobId}`);
      sourceRef.current = source;

      source.addEventListener("status", (event) => {
        const data = JSON.parse(event.data);
        setStatus(data.stage || "Processing...");
        setProgress(data.progress ?? 0);
        setLastUpdate(data.last_update || "");
        if (data.status === "completed") {
          setTranscript(data.result?.transcript || "");
          setNotes(data.result?.notes || "");
          setLiveNotes("");
          setDownloadUrl(`http://127.0.0.1:5000/download-pdf?job_id=${jobId}`);
          setProcessing(false);
          setStatus("Completed.");
          setProgress(100);
          closeSource();
          resolve(true);
        }
        if (data.status === "failed") {
          setProcessing(false);
          setStatus(data.stage || "Processing failed.");
          closeSource();
          reject(new Error(data.error || "Processing failed."));
        }
      });

      source.addEventListener("notes", (event) => {
        const data = JSON.parse(event.data);
        if (data.chunk) {
          setLiveNotes((prev) => {
            const next = prev + data.chunk;
            const matches = next.match(/(^|\n)(#+?\s*[A-Za-z0-9].*)/g);
            if (matches) {
              const lastHeading = matches[matches.length - 1].trim();
              setPreviewHeading(lastHeading.replace(/^#+\s*/, ""));
            }
            return next;
          });
        }
      });

      source.onerror = (error) => {
        console.error("SSE error", error);
        setProcessing(false);
        closeSource();
        reject(new Error("Stream connection failed."));
      };
    });
  };

  const uploadFile = async () => {

    if (!file) {
      alert("Choose a file");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    setProcessing(true);
    setStatus("Uploading file...");
    setProgress(0);
    setTranscript("");
    setNotes("");

    try {
      const response = await axios.post(
        "http://127.0.0.1:5000/upload",
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" }
        }
      );

      await waitForJob(response.data.job_id);
    } catch (error) {
      setProcessing(false);
      setProgress(0);
      setStatus("");
      console.error(error);
      alert(error.response?.data?.error || error.message || "Upload failed");
    }
  };

  const processYoutube = async () => {

    if (!youtubeUrl) {
      alert("Enter YouTube URL");
      return;
    }

    setProcessing(true);
    setStatus("Starting YouTube processing...");
    setProgress(0);
    setTranscript("");
    setNotes("");

    try {
      const response = await axios.post(
        "http://127.0.0.1:5000/youtube",
        {
          url: youtubeUrl
        }
      );

      await waitForJob(response.data.job_id);
    } catch (error) {
      setProcessing(false);
      setProgress(0);
      setStatus("");
      console.error(error);
      alert(error.response?.data?.error || error.message || "YouTube processing failed");
    }
  };

  const spinnerStyle = {
    width: "24px",
    height: "24px",
    border: "4px solid #ddd",
    borderTop: "4px solid #333",
    borderRadius: "50%",
    animation: "spin 1s linear infinite"
  };

  return (

    <div style={{ padding: "30px", maxWidth: "900px" }}>
      <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>

      <h1>Lecture AI</h1>

      <div style={{ marginBottom: "16px" }}>
        <input
          type="file"
          disabled={processing}
          onChange={(e) => setFile(e.target.files[0])}
        />
        <button
          disabled={processing || !file}
          onClick={uploadFile}
          style={{ marginLeft: "10px" }}
        >
          Upload
        </button>
      </div>

      <hr />

      <div style={{ margin: "16px 0" }}>
        <h3>OR</h3>

        <input
          type="text"
          placeholder="Paste YouTube URL"
          value={youtubeUrl}
          disabled={processing}
          onChange={(e) => setYoutubeUrl(e.target.value)}
          style={{ width: "500px" }}
        />

        <button
          disabled={processing || !youtubeUrl}
          onClick={processYoutube}
          style={{ marginLeft: "10px" }}
        >
          Generate From YouTube
        </button>
      </div>

      <div style={{ margin: "16px 0", minHeight: "36px" }}>
        {processing ? (
          <div style={{ display: "flex", alignItems: "center" }}>
            <div style={spinnerStyle} />
            <span style={{ marginLeft: "12px", fontWeight: "600" }}>{status}</span>
              <div style={{ marginLeft: 12, width: 220 }}>
                <div style={{ height: 8, background: "#eee", borderRadius: 4, overflow: "hidden", marginTop: 8 }}>
                  <div style={{ width: `${progress}%`, height: "100%", background: "#3b82f6" }} />
                </div>
                <div style={{ fontSize: 12, color: "#666", marginTop: 6 }}>{progress}% — {lastUpdate ? `Updated ${new Date(lastUpdate).toLocaleTimeString()}` : ""}</div>
              </div>
          </div>
        ) : (
          status && <div style={{ fontWeight: "600" }}>{status}</div>
        )}
      </div>

      <hr />

      <h2>Transcript</h2>

      <p>{transcript}</p>

      <hr />

      <h2>Live Notes Preview</h2>
      <div style={{ display: "flex", alignItems: "center", marginBottom: 8 }}>
        <span style={{ fontSize: 14, fontWeight: 600, color: "#111" }}>Current Section:</span>
        <span style={{ marginLeft: 8, fontSize: 14, color: "#2563eb" }}>{previewHeading}</span>
      </div>
      <div style={{
        minHeight: "180px",
        border: "1px solid #ddd",
        borderRadius: 8,
        padding: 16,
        background: "#f9fafb",
        whiteSpace: "pre-wrap",
        fontFamily: "ui-monospace, Menlo, Monaco, Consolas, 'Courier New', monospace",
        color: "#111",
        overflow: "auto"
      }}>
        {liveNotes || (processing ? "Streaming notes preview..." : "No live preview yet.")}
      </div>

      <hr />

      <h2>Final Notes</h2>

      <pre style={{ whiteSpace: "pre-wrap" }}>{notes}</pre>

      <br />

      <a href={currentJobId ? `http://127.0.0.1:5000/download-pdf?job_id=${currentJobId}` : downloadUrl} target="_blank" rel="noreferrer">
        <button disabled={processing}>
          Download PDF
        </button>
      </a>

    </div>

  );
}

export default App;
