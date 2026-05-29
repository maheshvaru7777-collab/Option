import { useEffect, useRef, useState, useCallback } from "react";

/**
 * useLiveTicks — opens a WebSocket to the backend and subscribes to symbols.
 * Returns an object: { ticks: { [symbol]: tickPayload }, status: 'connecting'|'open'|'closed' }
 *
 * `symbols` should be an array of internal symbols like ["NIFTY","RELIANCE"].
 * Component is responsible for memoizing the symbols array.
 */
export default function useLiveTicks(symbols) {
  const [ticks, setTicks] = useState({});
  const [status, setStatus] = useState("idle");
  const wsRef = useRef(null);
  const reconnectRef = useRef(0);
  const symbolsRef = useRef(symbols);
  symbolsRef.current = symbols;

  const connect = useCallback(() => {
    const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "";
    const wsUrl = BACKEND_URL.replace(/^http/, "ws") + "/api/ws/ticks";
    setStatus("connecting");
    let ws;
    try {
      ws = new WebSocket(wsUrl);
    } catch (e) {
      setStatus("closed");
      return;
    }
    wsRef.current = ws;

    ws.onopen = () => {
      setStatus("open");
      reconnectRef.current = 0;
      if (symbolsRef.current && symbolsRef.current.length > 0) {
        ws.send(JSON.stringify({ action: "subscribe", symbols: symbolsRef.current }));
      }
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "tick") {
          // Strip Fyers prefix to internal symbol for easier consumption
          const internal = fyersToInternal(data.symbol);
          setTicks((prev) => ({ ...prev, [internal]: { ...data, internal_symbol: internal } }));
        }
      } catch (_) {}
    };

    ws.onclose = () => {
      setStatus("closed");
      // exponential backoff reconnect, max 30s
      const delay = Math.min(30000, 1000 * Math.pow(2, reconnectRef.current));
      reconnectRef.current += 1;
      setTimeout(() => {
        if (wsRef.current === ws) connect();
      }, delay);
    };

    ws.onerror = () => {
      try { ws.close(); } catch (_) {}
    };
  }, []);

  useEffect(() => {
    connect();
    return () => {
      const ws = wsRef.current;
      wsRef.current = null;
      try { ws?.close(); } catch (_) {}
    };
  }, [connect]);

  // When symbols change, re-subscribe
  useEffect(() => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN && symbols && symbols.length > 0) {
      ws.send(JSON.stringify({ action: "subscribe", symbols }));
    }
  }, [symbols]);

  return { ticks, status };
}

function fyersToInternal(fy) {
  if (!fy) return fy;
  const indices = {
    "NSE:NIFTY50-INDEX": "NIFTY",
    "NSE:NIFTYBANK-INDEX": "BANKNIFTY",
    "NSE:FINNIFTY-INDEX": "FINNIFTY",
    "NSE:MIDCPNIFTY-INDEX": "MIDCPNIFTY",
    "BSE:SENSEX-INDEX": "SENSEX",
    "NSE:INDIAVIX-INDEX": "INDIAVIX",
  };
  if (indices[fy]) return indices[fy];
  if (fy.startsWith("NSE:") && fy.endsWith("-EQ")) return fy.slice(4, -3);
  return fy;
}
