import React from "react";
import ReactDOM from "react-dom/client";
import { Download, Loader2, Play, Sparkles, Volume2 } from "lucide-react";
import "./styles.css";

type Voice = {
  id: string;
  gender: "female" | "male" | string;
  display_name: string;
};

const DEFAULT_TEXT = "你好，欢迎使用本地中文语音合成服务。";

function App() {
  const [text, setText] = React.useState(DEFAULT_TEXT);
  const [voices, setVoices] = React.useState<Voice[]>([]);
  const [voice, setVoice] = React.useState("");
  const [speed, setSpeed] = React.useState(1);
  const [isLoadingVoices, setIsLoadingVoices] = React.useState(true);
  const [isGenerating, setIsGenerating] = React.useState(false);
  const [error, setError] = React.useState("");
  const [audioUrl, setAudioUrl] = React.useState("");
  const [audioBlob, setAudioBlob] = React.useState<Blob | null>(null);

  React.useEffect(() => {
    let ignore = false;

    async function loadVoices() {
      try {
        const response = await fetch("/api/voices");
        if (!response.ok) {
          throw new Error(`音色加载失败：${response.status}`);
        }
        const data = (await response.json()) as Voice[];
        if (!ignore) {
          setVoices(data);
          setVoice(data[0]?.id ?? "");
        }
      } catch (err) {
        if (!ignore) {
          setError(err instanceof Error ? err.message : "音色加载失败");
        }
      } finally {
        if (!ignore) {
          setIsLoadingVoices(false);
        }
      }
    }

    loadVoices();
    return () => {
      ignore = true;
    };
  }, []);

  React.useEffect(() => {
    return () => {
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    };
  }, [audioUrl]);

  const charCount = text.trim().length;
  const canGenerate = charCount > 0 && Boolean(voice) && !isGenerating;

  async function generateAudio() {
    if (!canGenerate) {
      return;
    }

    setError("");
    setIsGenerating(true);

    try {
      const response = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          voice,
          speed,
          format: "wav",
        }),
      });

      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        throw new Error(formatApiError(payload, response.status));
      }

      const blob = await response.blob();
      const nextUrl = URL.createObjectURL(blob);
      setAudioBlob(blob);
      setAudioUrl((previousUrl) => {
        if (previousUrl) {
          URL.revokeObjectURL(previousUrl);
        }
        return nextUrl;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "生成失败");
    } finally {
      setIsGenerating(false);
    }
  }

  function downloadAudio() {
    if (!audioBlob) {
      return;
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(audioBlob);
    link.download = `kokoro-${voice || "voice"}.wav`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <main className="app-shell">
      <section className="workspace">
        <header className="topbar">
          <div className="brand">
            <Volume2 aria-hidden="true" size={26} />
            <div>
              <h1>Kokoro 中文 TTS</h1>
              <p>本地 CPU 语音合成</p>
            </div>
          </div>
          <div className="status-pill">{isLoadingVoices ? "加载音色中" : `${voices.length} 个音色`}</div>
        </header>

        <div className="editor-grid">
          <section className="input-panel" aria-label="文本输入">
            <div className="panel-heading">
              <h2>文本</h2>
              <span>{charCount} / 5000</span>
            </div>
            <textarea
              value={text}
              maxLength={5000}
              onChange={(event) => setText(event.target.value)}
              placeholder="输入要合成的中文或中英混排文本"
            />
          </section>

          <aside className="control-panel" aria-label="合成控制">
            <label className="field">
              <span>音色</span>
              <select value={voice} disabled={isLoadingVoices} onChange={(event) => setVoice(event.target.value)}>
                {voices.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.display_name} · {item.id}
                  </option>
                ))}
              </select>
            </label>

            <label className="field">
              <span>语速 {speed.toFixed(1)}x</span>
              <input
                type="range"
                min="0.5"
                max="2"
                step="0.1"
                value={speed}
                onChange={(event) => setSpeed(Number(event.target.value))}
              />
            </label>

            <button className="primary-button" type="button" disabled={!canGenerate} onClick={generateAudio}>
              {isGenerating ? <Loader2 className="spin" size={19} aria-hidden="true" /> : <Sparkles size={19} aria-hidden="true" />}
              <span>{isGenerating ? "生成中" : "生成"}</span>
            </button>

            {error && <div className="error-box">{error}</div>}

            <div className="player-panel">
              <div className="player-title">
                <Play size={18} aria-hidden="true" />
                <span>试听</span>
              </div>
              <audio controls src={audioUrl} />
              <button className="secondary-button" type="button" disabled={!audioBlob} onClick={downloadAudio}>
                <Download size={18} aria-hidden="true" />
                <span>下载 WAV</span>
              </button>
            </div>
          </aside>
        </div>
      </section>
    </main>
  );
}

function formatApiError(payload: unknown, status: number) {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string") {
      return detail;
    }
    if (Array.isArray(detail) && detail[0] && typeof detail[0] === "object" && "msg" in detail[0]) {
      return String((detail[0] as { msg: unknown }).msg);
    }
  }
  return `请求失败：${status}`;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
