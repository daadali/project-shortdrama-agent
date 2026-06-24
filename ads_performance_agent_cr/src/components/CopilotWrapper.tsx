"use client";

import { CopilotKit } from "@copilotkit/react-core";
import { createContext, useEffect, useState, useRef } from "react";

export const ThreadContext = createContext<{
  threadId: string | undefined;
  setThreadId: (id: string | undefined) => void;
}>({ threadId: undefined, setThreadId: () => {} });

export function CopilotWrapper({ children }: { children: React.ReactNode }) {
  // Helper to synchronously resolve initial session email from local cookie fallback
  const getInitialEmail = () => {
    if (typeof window !== 'undefined') {
      const match = document.cookie.match(new RegExp('(^| )local_user_email=([^;]+)'));
      if (match) return match[2];
    }
    return null;
  };

  const [headers, setHeaders] = useState<Record<string, string>>(() => {
    const email = getInitialEmail();
    return email ? { "x-local-user-email": email } : {};
  });
  
  const lastTokenOrEmailRef = useRef<string | null>(getInitialEmail());
  
  const [threadId, setThreadId] = useState<string | undefined>(() => {
    if (typeof window !== 'undefined') {
      return window.crypto.randomUUID();
    }
    return "initial-session-uuid";
  });

  useEffect(() => {
    console.log(" [FRONTEND COPILOT WRAPPER] Active threadId changed to:", threadId);
  }, [threadId]);

  useEffect(() => {
    const decodeIapEmail = (token: string): string | null => {
      try {
        const parts = token.split('.');
        if (parts.length !== 3) return null;
        const payload = JSON.parse(atob(parts[1]));
        // IAP JWT payload typically holds the user's email in 'email' or 'sub' claim
        return payload.email || payload.sub || null;
      } catch (e) {
        return null;
      }
    };

    const fetchToken = async () => {
      try {
        const res = await fetch("/api/iap-token");
        const data = await res.json();
        if (data.token) {
          const email = decodeIapEmail(data.token) || "demo_user";
          if (lastTokenOrEmailRef.current !== email) {
            const isInitial = lastTokenOrEmailRef.current === null;
            lastTokenOrEmailRef.current = email;
            setHeaders({ "x-goog-iap-jwt-assertion": data.token });
            console.log("Fetched fresh IAP token for user:", email);
            
            // Only generate a fresh thread ID if it's a real transition, not the initial mount resolution!
            if (!isInitial) {
              const newId = window.crypto.randomUUID();
              setThreadId(newId);
            }
          } else {
            // Even if the user identity remains identical, if the raw token string renewed its signature/timestamp,
            // we update our headers to use the fresh token, but STRICTLY do not reset the active threadId!
            setHeaders((prev) => {
              if (prev["x-goog-iap-jwt-assertion"] !== data.token) {
                return { "x-goog-iap-jwt-assertion": data.token };
              }
              return prev;
            });
          }
        } else {
          // Fallback to cookie for local testing
          const match = document.cookie.match(new RegExp('(^| )local_user_email=([^;]+)'));
          if (match) {
            const email = match[2];
            if (lastTokenOrEmailRef.current !== email) {
              const isInitial = lastTokenOrEmailRef.current === null;
              lastTokenOrEmailRef.current = email;
              setHeaders({ "x-local-user-email": email });
              console.log("Found local user email in cookie:", email);
              
              // Only generate a fresh thread ID if it's a real transition, not the initial mount resolution!
              if (!isInitial) {
                const newId = window.crypto.randomUUID();
                setThreadId(newId);
              }
            }
          } else {
            if (lastTokenOrEmailRef.current !== null) {
              lastTokenOrEmailRef.current = null;
              setHeaders({});
              console.log("Cleared authentication headers (anonymous)");
              
              // Force fresh thread session on signout (which is a real transition)
              const newId = window.crypto.randomUUID();
              setThreadId(newId);
            }
          }
        }
      } catch (e) {
        console.error("Failed to fetch IAP token:", e);
      }
    };

    fetchToken();
    // Poll every 5 minutes (300,000 ms) to safely capture IAP token renewals for long-running sessions
    const interval = setInterval(fetchToken, 300000);
    return () => clearInterval(interval);
  }, []);

  return (
    <ThreadContext.Provider value={{ threadId, setThreadId }}>
      <CopilotKit 
        runtimeUrl="/api/copilotkit" 
        agent="my_agent" 
        headers={{
          ...headers,
          ...(threadId ? { "x-copilotkit-thread-id": threadId } : {}),
        }} 
        threadId={threadId} 
        enableInspector={false}
      >
        {children}
      </CopilotKit>
    </ThreadContext.Provider>
  );
}
