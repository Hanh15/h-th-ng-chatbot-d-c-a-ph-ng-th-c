"use client";

import { useState, useRef, useEffect } from "react";
import {
  Send,
  ShieldAlert,
  BookOpen,
  User,
  Bot,
  Loader2,
  Camera,
  Mic,
  Info,
} from "lucide-react";
import ReactMarkdown from "react-markdown";

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: string[];
  warnings?: string[];
  agent_type?: string;
  confidence?: number;
  severity?: number;
};

type ClarificationPanel = {
  mode?: string;
  pendingIntent?: string;
  questions: string[];
  options: string[];
};

const QUICK_REPLIES_BY_INTENT: Record<string, string[]> = {
  interaction_checker: [
    "Tôi không rõ tên thuốc",
    "Tôi đang dùng 1 loại thuốc",
    "Tôi định uống thêm 1 viên",
  ],
  dosage_advisor: [
    "Tôi uống 1 viên mỗi lần",
    "Tôi không nhớ hàm lượng",
    "Đối tượng cân nặng 15kg",
  ],
};

const API_BASE_URL = "http://127.0.0.1:8000";

export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "HỆ THỐNG TRỢ LÝ DƯỢC PHẨM LÂM SÀNG\n\nChào bạn, hệ thống sẵn sàng hỗ trợ các nghiệp vụ:\n1. TRA CỨU: Thông tin hoạt chất và biệt dược.\n2. KIỂM TRA: Tương tác và phản ứng phụ.\n3. TƯ VẤN: Liều dùng an toàn theo đối tượng.\n\nBạn có thể nhập tên thuốc hoặc sử dụng chức năng chụp ảnh đơn thuốc để hệ thống kiểm tra giúp bạn.",
    },
  ]);

  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState<"checking" | "online" | "offline">("checking");
  const [clarificationPanel, setClarificationPanel] = useState<ClarificationPanel | null>(null);
  const [clarificationAnswer, setClarificationAnswer] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    checkConnection();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, clarificationPanel]);

  const checkConnection = async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/health`);
      if (res.ok) setStatus("online");
      else setStatus("offline");
    } catch {
      setStatus("offline");
    }
  };

  const handleVisionAI = () => {
    fileInputRef.current?.click();
  };

  const appendAssistantMessage = (data: {
    message?: string;
    sources?: string[];
    warnings?: string[];
    agent_type?: string;
    confidence?: number;
    severity?: number;
  }) => {
    const assistantMessage: Message = {
      id: (Date.now() + 1).toString(),
      role: "assistant",
      content: data.message || "Không có phản hồi từ hệ thống.",
      sources: data.sources,
      warnings: data.warnings,
      agent_type: data.agent_type,
      confidence: data.confidence,
      severity: data.severity,
    };

    setMessages((prev) => [...prev, assistantMessage]);
  };

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim();
    if (!text) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: text,
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);

    try {
      const res = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: text,
        }),
      });

      if (!res.ok) {
        const errorText = await res.text();
        throw new Error(`Server Error: ${errorText}`);
      }

      const data = await res.json();

      if (data.metadata) {
        const clarificationContext = data.metadata?.clarification_context || {};
        if (
          data.metadata?.requires_clarification ||
          (clarificationContext.options && clarificationContext.options.length > 0)
        ) {
          setClarificationPanel({
            mode: clarificationContext.mode,
            pendingIntent: clarificationContext.pending_intent,
            questions: clarificationContext.follow_up_questions || [],
            options: clarificationContext.options || [],
          });
        } else {
          setClarificationPanel(null);
          setClarificationAnswer("");
        }
      }

      appendAssistantMessage(data);
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : "Không xác định";
      console.error("Fetch Error:", error);

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          role: "assistant",
          content: `CRITICAL ERROR: LỖI KẾT NỐI: ${message}`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleImageUpload = async (file: File) => {
    setIsLoading(true);

    try {
      const displayText = input.trim()
        ? `[Ảnh đã gửi] ${input.trim()}`
        : "[Ảnh đã gửi]";

      const userPreview: Message = {
        id: Date.now().toString(),
        role: "user",
        content: displayText,
      };

      setMessages((prev) => [...prev, userPreview]);

      const formData = new FormData();
      formData.append("file", file);

      if (input.trim()) {
        formData.append("user_message", input.trim());
      }

      setInput("");

      const res = await fetch(`${API_BASE_URL}/api/image-chat`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errorText = await res.text();
        throw new Error(`Server Error: ${errorText}`);
      }

      const data = await res.json();

      if (data.status === "needs_clarification") {
        setMessages((prev) => [
          ...prev,
          {
            id: (Date.now() + 1).toString(),
            role: "assistant",
            content:
              data.message ||
              data.clarification_question ||
              "Tôi chưa đọc rõ ảnh này. Bạn vui lòng gửi ảnh rõ hơn.",
            agent_type: "image_clarification",
            confidence: data.image_analysis?.vision_confidence || 0.0,
          },
        ]);
        return;
      }

      appendAssistantMessage(data);
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : "Không xác định";
      console.error("Image Upload Error:", error);

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          role: "assistant",
          content: `CRITICAL ERROR: LỖI KẾT NỐI ẢNH: ${message}`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await sendMessage(input);
  };

  const sendQuickReply = async (text: string) => {
    if (isLoading) return;
    await sendMessage(text);
  };

  return (
    <div className="flex flex-col h-screen bg-slate-50 text-gray-900 font-sans text-lg">
      <header className="bg-white border-b py-5 px-6 shadow-sm flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center space-x-4">
          <div className="bg-blue-700 p-3 rounded-2xl text-white shadow-lg">
            <Bot size={28} />
          </div>
          <div>
            <h1 className="text-2xl font-black tracking-tight text-slate-800 uppercase">
              Hệ thống <span className="text-blue-700">Dược phẩm</span>
            </h1>
            <p className="text-[11px] text-slate-500 font-mono -mt-0.5 uppercase tracking-[0.2em] font-bold">
              Clinical AI v2.2.1 | Pro-Mode
            </p>
          </div>
        </div>

        <div className="flex items-center">
          <div
            className={`flex items-center space-x-2 px-4 py-2 rounded-full text-xs font-black border-2 ${
              status === "online"
                ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                : status === "checking"
                ? "bg-amber-50 text-amber-700 border-amber-200"
                : "bg-red-50 text-red-700 border-red-200"
            }`}
          >
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                status === "online"
                  ? "bg-emerald-500"
                  : status === "checking"
                  ? "bg-amber-500"
                  : "bg-red-500"
              }`}
            />
            <span>
              {status === "online"
                ? "HỆ THỐNG SẴN SÀNG"
                : status === "checking"
                ? "ĐANG KIỂM TRA KẾT NỐI"
                : "MẤT KẾT NỐI"}
            </span>
          </div>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto p-4 sm:p-8 w-full max-w-5xl mx-auto">
        <div className="space-y-10 pb-16">
          {messages.map((m) => (
            <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`flex space-x-5 max-w-[92%] ${
                  m.role === "user" ? "flex-row-reverse space-x-reverse" : "flex-row"
                }`}
              >
                <div
                  className={`w-12 h-12 rounded-2xl flex items-center justify-center flex-shrink-0 shadow-lg ${
                    m.role === "user" ? "bg-blue-700 text-white" : "bg-slate-800 text-white"
                  }`}
                >
                  {m.role === "user" ? <User size={26} /> : <Bot size={26} />}
                </div>

                <div className="flex flex-col space-y-4 w-full">
                  <div
                    className={`p-6 rounded-3xl shadow-md border-2 ${
                      m.role === "user"
                        ? "bg-white border-blue-100 text-slate-800 rounded-tr-none"
                        : m.severity === 5
                        ? "bg-red-700 text-white rounded-tl-none border-red-900 shadow-2xl"
                        : m.severity === 4
                        ? "bg-red-50 border-red-300 text-red-950 rounded-tl-none font-bold"
                        : "bg-white border-slate-200 text-slate-800 rounded-tl-none"
                    }`}
                  >
                    <div
                      className={`prose prose-lg max-w-none ${
                        m.severity === 5 ? "prose-invert text-white" : "text-slate-900"
                      }`}
                    >
                      <ReactMarkdown>{m.content}</ReactMarkdown>
                    </div>

                    {m.severity === 5 && (
                      <button
                        className="mt-6 w-full bg-white text-red-700 hover:bg-slate-100 py-4 rounded-2xl text-base font-black transition-all shadow-lg uppercase tracking-wider"
                        onClick={() => alert("LOG: Đã ghi nhận xác nhận cảnh báo nguy hiểm.")}
                      >
                        XÁC NHẬN ĐÃ ĐỌC CẢNH BÁO
                      </button>
                    )}
                  </div>

                  {m.warnings && m.warnings.length > 0 && m.severity && m.severity >= 3 && (
                    <div
                      className={`p-6 rounded-r-3xl text-base shadow-sm flex items-start space-x-5 border-l-8 ${
                        m.severity >= 4
                          ? "bg-red-50 border-red-500 text-red-900"
                          : "bg-amber-50 border-amber-500 text-amber-900"
                      }`}
                    >
                      <ShieldAlert
                        className={`w-8 h-8 flex-shrink-0 ${
                          m.severity >= 4 ? "text-red-600" : "text-amber-600"
                        }`}
                      />
                      <div className="flex-1">
                        <p
                          className={`font-black uppercase text-xs tracking-widest mb-2 underline decoration-2 ${
                            m.severity >= 4 ? "text-red-700" : "text-amber-700"
                          }`}
                        >
                          CẢNH BÁO AN TOÀN Y TẾ
                        </p>
                        <ul className="list-disc pl-5 space-y-2 font-bold">
                          {m.warnings.map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}

                  {m.sources && m.sources.length > 0 && (
                    <div className="bg-slate-100 border-2 border-slate-200 p-5 rounded-2xl text-slate-700 text-sm shadow-inner">
                      <div className="flex items-center space-x-3 mb-3">
                        <BookOpen className="w-5 h-5 text-blue-700" />
                        <span className="font-black uppercase tracking-widest text-xs">
                          NGUỒN TRÍ THỨC DƯỢC ĐIỂN
                        </span>
                      </div>
                      <div className="space-y-2">
                        {m.sources.map((s, i) => (
                          <a
                            key={i}
                            href={s}
                            target="_blank"
                            rel="noreferrer"
                            className="block truncate hover:text-blue-700 transition-colors font-bold underline"
                          >
                            {s}
                          </a>
                        ))}
                      </div>
                    </div>
                  )}

                  {m.agent_type && m.role === "assistant" && (
                    <div className="flex items-center space-x-3 text-xs text-slate-400 font-black uppercase tracking-widest pl-2">
                      <span className="bg-slate-200 px-3 py-1 rounded-full text-slate-700">
                        {m.agent_type}
                      </span>
                      <span>•</span>
                      <span>ĐỘ TIN CẬY: {Math.round((m.confidence || 0) * 100)}%</span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}

          {isLoading && (
            <div className="flex justify-start">
              <div className="flex space-x-5 max-w-[90%]">
                <div className="w-12 h-12 rounded-2xl bg-slate-800 text-white flex items-center justify-center shadow-lg">
                  <Bot size={26} />
                </div>
                <div className="bg-white border-2 border-slate-100 p-6 rounded-3xl rounded-tl-none shadow-md flex items-center space-x-5 text-slate-700">
                  <Loader2 className="w-8 h-8 animate-spin text-blue-700" />
                  <span className="text-lg font-black tracking-tight uppercase">
                    Đang phân tích y khoa...
                  </span>
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </main>

      <footer className="bg-white border-t p-6 sm:p-10 shadow-[0_-15px_50px_-15px_rgba(0,0,0,0.1)] z-10">
        {clarificationPanel && (
          <div className="max-w-5xl mx-auto mb-8 rounded-[40px] border-4 border-blue-100 bg-blue-50/80 p-8 shadow-2xl backdrop-blur-md">
            <div className="flex items-center space-x-3 mb-5">
              <div className="bg-blue-700 p-2 rounded-xl text-white">
                <Info size={20} />
              </div>
              <p className="text-sm font-black uppercase tracking-[0.2em] text-blue-900">
                XÁC MINH THÔNG TIN LÂM SÀNG
              </p>
            </div>

            <p className="mb-6 text-xl font-black text-slate-900 leading-tight">
              {clarificationPanel.questions[0] ||
                "Vui lòng bổ sung thông tin để hệ thống có thể tư vấn chính xác."}
            </p>

            {clarificationPanel.options.length > 0 && (
              <div className="mt-6 flex flex-wrap gap-4">
                {clarificationPanel.options.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    className="rounded-2xl border-4 border-white bg-white px-8 py-4 text-lg font-black text-blue-800 hover:bg-blue-700 hover:text-white hover:border-blue-700 transition-all shadow-lg active:scale-95"
                    onClick={() => void sendQuickReply(opt)}
                  >
                    {opt}
                  </button>
                ))}
              </div>
            )}

            <div className="mt-8 flex flex-wrap gap-3 border-t-2 border-blue-100 pt-6">
              <button
                type="button"
                className="rounded-2xl border-2 border-slate-200 bg-white px-5 py-2.5 text-sm font-black text-slate-600 hover:bg-slate-50 transition-all shadow-sm"
                onClick={() => void sendQuickReply("Tôi không nhớ rõ tên thuốc")}
              >
                Tôi không rõ tên thuốc
              </button>
              <button
                type="button"
                className="rounded-2xl border-2 border-blue-200 bg-blue-100 px-5 py-2.5 text-sm font-black text-blue-800 hover:bg-blue-200 transition-all shadow-sm"
                onClick={() => void sendQuickReply("Tư vấn dựa theo dữ liệu hiện có")}
              >
                Tư vấn theo dữ liệu hiện có
              </button>
            </div>
          </div>
        )}

        <div className="max-w-5xl mx-auto flex items-center space-x-4">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void handleImageUpload(file);
              e.currentTarget.value = "";
            }}
          />

          <button
            type="button"
            onClick={handleVisionAI}
            className="p-6 bg-slate-100 text-slate-700 rounded-[32px] hover:bg-slate-200 active:scale-90 transition-all shadow-md flex-shrink-0 border-2 border-slate-200"
            title="Chụp ảnh đơn thuốc"
          >
            <Camera size={32} />
          </button>

          <form onSubmit={handleSubmit} className="flex-1 flex items-center space-x-4">
            <div className="relative flex-1 group">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Nhập tên thuốc hoặc triệu chứng..."
                className="w-full pl-8 pr-20 py-6 rounded-[32px] border-4 border-slate-100 bg-slate-50 focus:bg-white focus:outline-none focus:border-blue-600 focus:ring-8 focus:ring-blue-50 transition-all text-xl text-slate-900 shadow-inner font-bold placeholder:text-slate-400"
                disabled={isLoading}
              />
              <div className="absolute right-6 top-1/2 -translate-y-1/2 flex items-center space-x-3">
                <Mic
                  size={24}
                  className="text-slate-400 hover:text-blue-700 cursor-pointer transition-colors"
                  onClick={() => alert("LOG: Tính năng Giọng nói đang được phát triển.")}
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={!input.trim() || isLoading}
              className="p-6 bg-blue-700 text-white rounded-[32px] hover:bg-blue-800 active:scale-90 disabled:opacity-50 disabled:grayscale transition-all shadow-2xl shadow-blue-200 flex-shrink-0"
            >
              <Send size={32} />
            </button>
          </form>
        </div>

        <div className="max-w-5xl mx-auto flex justify-between items-center mt-6 text-[10px] text-slate-500 font-black px-6 uppercase tracking-[0.25em]">
          <p className="flex items-center">
            <ShieldAlert size={12} className="mr-2 text-blue-700" />
            Medical Expert Mode Active
          </p>
          <p>Verified by Deterministic Safety Engine</p>
        </div>
      </footer>
    </div>
  );
}