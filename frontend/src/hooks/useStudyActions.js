import { useEffect, useState } from "react";
import { listStudyActions } from "../api/chat";

/** Study tools offered by the backend (FR-05.3 – labels are not hard-coded in the UI). */
export function useStudyActions() {
  const [actions, setActions] = useState([]);
  useEffect(() => {
    let cancelled = false;
    Promise.resolve(listStudyActions())
      .then((items) => !cancelled && setActions(Array.isArray(items) ? items : []))
      .catch(() => !cancelled && setActions([]));
    return () => {
      cancelled = true;
    };
  }, []);
  return actions;
}
