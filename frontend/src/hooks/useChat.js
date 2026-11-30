import { useCallback, useEffect, useState } from "react";
import * as chatApi from "../api/chat";
import { errorMessage } from "../api/client";

/** Chat thread for one document: history, Bedrock session id, pending + error state. */
export function useChat(documentId) {
  const [messages, setMessages] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [pending, setPending] = useState(null); // question being answered
  const [error, setError] = useState(null); // {message, question}
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setMessages([]);
    setSessionId(null);
    setPending(null);
    setError(null);
    if (!documentId) return undefined;
    setLoading(true);
    chatApi
      .getChatHistory(documentId)
      .then((items) => {
        if (cancelled) return;
        setMessages(items);
        const last = items[items.length - 1];
        setSessionId(last?.session_id ?? null);
      })
      .catch((err) => !cancelled && setError({ message: errorMessage(err), question: null }))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [documentId]);

  const send = useCallback(
    async (question) => {
      const q = question.trim();
      if (!q || !documentId) return false;
      setPending(q);
      setError(null);
      try {
        const msg = await chatApi.askQuestion(documentId, q, sessionId);
        setMessages((prev) => [...prev, msg]);
        setSessionId(msg.session_id ?? null);
        return true;
      } catch (err) {
        setError({ message: errorMessage(err), question: q });
        return false;
      } finally {
        setPending(null);
      }
    },
    [documentId, sessionId],
  );

  const clear = useCallback(async () => {
    if (!documentId) return;
    try {
      await chatApi.clearChatHistory(documentId);
      setMessages([]);
      setSessionId(null); // FR-06.3: new Bedrock session
      setError(null);
    } catch (err) {
      setError({ message: errorMessage(err), question: null });
    }
  }, [documentId]);

  return { messages, pending, error, loading, send, clear, sessionId };
}
