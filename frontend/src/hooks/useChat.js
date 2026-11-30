import { useCallback, useEffect, useState } from "react";
import * as chatApi from "../api/chat";
import { errorMessage, requestId } from "../api/client";

/** Chat thread for one document: history, Bedrock session id, pending + error state. */
export function useChat(documentId) {
  const [messages, setMessages] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [pending, setPending] = useState(null); // text shown while answering
  const [error, setError] = useState(null); // {message, requestId, retry?}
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
      .catch((err) => !cancelled && setError({ message: errorMessage(err), requestId: requestId(err) }))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [documentId]);

  // Shared request flow for questions and study tools; `retry` re-runs the same call.
  const perform = useCallback(
    async (pendingText, call, retry) => {
      setPending(pendingText);
      setError(null);
      try {
        const msg = await call();
        setMessages((prev) => [...prev, msg]);
        setSessionId(msg.session_id ?? null);
        return true;
      } catch (err) {
        setError({ message: errorMessage(err), requestId: requestId(err), retry });
        return false;
      } finally {
        setPending(null);
      }
    },
    [],
  );

  const send = useCallback(
    async (question) => {
      const q = question.trim();
      if (!q || !documentId) return false;
      return perform(q, () => chatApi.askQuestion(documentId, q, sessionId), () => send(q));
    },
    [documentId, sessionId, perform],
  );

  /** FR-05: run a backend study tool (summary / topics / questions). */
  const runAction = useCallback(
    async (action) => {
      if (!documentId) return false;
      return perform(
        action.label,
        () => chatApi.runStudyAction(documentId, action.key, sessionId),
        () => runAction(action),
      );
    },
    [documentId, sessionId, perform],
  );

  const clear = useCallback(async () => {
    if (!documentId) return;
    try {
      await chatApi.clearChatHistory(documentId);
      setMessages([]);
      setSessionId(null); // FR-06.3: new Bedrock session
      setError(null);
    } catch (err) {
      setError({ message: errorMessage(err), requestId: requestId(err) });
    }
  }, [documentId]);

  return { messages, pending, error, loading, send, runAction, clear, sessionId };
}
