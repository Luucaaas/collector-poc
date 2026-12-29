import { useEffect, useState } from "react";
import { ApiError, describeError } from "./errors";

/**
 * Runs `load` at mount, then `intervalMs` after the end of each run, with the rules of the notifications
 * feed: one request at a time, nothing while the tab is hidden or once unmounted. A 404 (the resource
 * does not exist for this user) and a 422 (malformed identifier in the URL) are final: polling stops. `load` must be memoized (`useCallback`) and
 * must not update the state once its signal is aborted.
 */
export function usePolling(load: (signal: AbortSignal) => Promise<void>, intervalMs: number) {
  const [state, setState] = useState<{ message: string | null; notFound: boolean }>({ message: null, notFound: false });

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | null = null;
    let disposed = false;
    const visible = () => document.visibilityState === "visible";

    async function poll() {
      if (disposed || controller || !visible()) return;
      clearTimeout(timer);
      const current = new AbortController();
      controller = current;
      try {
        await load(current.signal);
        if (!current.signal.aborted) setState({ message: null, notFound: false });
      } catch (error) {
        if (!current.signal.aborted) {
          const notFound = error instanceof ApiError && (error.status === 404 || error.status === 422);
          if (notFound) disposed = true;
          setState({ message: describeError(error), notFound });
        }
      } finally {
        if (controller === current) controller = null;
        if (!current.signal.aborted && !disposed && visible()) timer = setTimeout(() => void poll(), intervalMs);
      }
    }

    function onVisibilityChange() {
      if (visible()) {
        void poll();
      } else {
        clearTimeout(timer);
        controller?.abort();
        controller = null;
      }
    }

    document.addEventListener("visibilitychange", onVisibilityChange);
    void poll();
    return () => {
      disposed = true;
      clearTimeout(timer);
      controller?.abort();
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [load, intervalMs]);

  return state;
}
