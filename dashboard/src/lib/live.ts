// The browser's one connection to the live service (plan 7.2): Server-Sent Events from
// /live/stream. The browser never calls TronGrid and never holds a key. Each message is checked
// with Zod (lib/messages) before it reaches the store; one that fails is dropped.

import { useEffect } from "react";
import { useLive } from "../store/live";
import { parse } from "./messages";

const KINDS = [
  "block",
  "transfers",
  "vote",
  "freeze",
  "release",
  "destroy",
  "trial_reveal",
  "health",
];

export function useLiveStream(url = "/live/stream"): void {
  useEffect(() => {
    const { receive, setConnected } = useLive.getState();
    const source = new EventSource(url);
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);
    const handler = (event: MessageEvent<string>) => {
      const m = parse(event.data);
      if (m) receive(m);
    };
    for (const kind of KINDS) source.addEventListener(kind, handler);
    return () => {
      for (const kind of KINDS) source.removeEventListener(kind, handler);
      source.close();
    };
  }, [url]);
}
